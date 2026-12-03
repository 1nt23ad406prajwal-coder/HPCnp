import multiprocessing as mp
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import joblib
import numpy as np
import pandas as pd

from ml.predict import _categorize_risk

# Worker-local state (populated once per spawned worker process)
_WORKER_BUNDLE: Optional[Dict[str, Any]] = None


def _init_worker(artifact_path: str) -> None:
    global _WORKER_BUNDLE
    _WORKER_BUNDLE = joblib.load(artifact_path)


def _process_batch_worker(batch_items: List[Tuple[int, Dict[str, Any]]]) -> Dict[str, Any]:
    """Top-level worker function compatible with Windows multiprocessing spawn."""
    global _WORKER_BUNDLE
    if _WORKER_BUNDLE is None:
        raise RuntimeError("Worker model bundle was not initialized.")

    bundle = _WORKER_BUNDLE
    pipeline = bundle["pipeline"]
    feature_columns: List[str] = bundle["feature_columns"]
    numerical_cols = set(bundle.get("numerical_cols", []))
    classes: List[str] = bundle["classes"]
    is_calibrated = bool(bundle.get("is_calibrated", False))
    threshold = float(bundle.get("decision_threshold", 0.5))
    has_proba = hasattr(pipeline, "predict_proba")

    results: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    valid_indices: List[int] = []
    valid_rows: List[Dict[str, Any]] = []

    for rec_idx, rec in batch_items:
        try:
            row = {}
            for col in feature_columns:
                val = rec.get(col)
                if col in numerical_cols:
                    row[col] = float(val) if val is not None and val != "" else np.nan
                else:
                    row[col] = str(val) if val is not None else np.nan
            valid_indices.append(rec_idx)
            valid_rows.append(row)
        except Exception as exc:
            errors.append({"record_index": rec_idx, "error": str(exc)})

    if valid_rows:
        try:
            df = pd.DataFrame(valid_rows, columns=feature_columns)
            pred_indices = pipeline.predict(df)
            probs = pipeline.predict_proba(df) if has_proba else None

            for i, rec_idx in enumerate(valid_indices):
                pred_idx = int(pred_indices[i])
                pos_idx = 1 if len(classes) == 2 else pred_idx
                raw_prob = float(probs[i][pos_idx]) if probs is not None else None
                results.append(
                    {
                        "record_index": rec_idx,
                        "predicted_class": str(classes[pred_idx]),
                        "risk_category": _categorize_risk(
                            classes,
                            pred_idx,
                            raw_prob if is_calibrated else None,
                            threshold=threshold,
                        ),
                        "probability": (
                            round(raw_prob, 4) if (raw_prob is not None and is_calibrated) else None
                        ),
                    }
                )
        except Exception as exc:
            for rec_idx in valid_indices:
                errors.append({"record_index": rec_idx, "error": str(exc)})

    return {"results": results, "errors": errors}


def _chunk_records(
    records: List[Dict[str, Any]], batch_size: int
) -> List[List[Tuple[int, Dict[str, Any]]]]:
    indexed = list(enumerate(records))
    return [indexed[i : i + batch_size] for i in range(0, len(indexed), batch_size)]


def run_parallel_predictions(
    artifact_path: str | Path,
    records: List[Dict[str, Any]],
    worker_count: Optional[int] = None,
    batch_size: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Distribute prediction batches across local worker processes using Python
    multiprocessing. Designed as a local parallel-processing engine inspired by
    HPC principles.
    """
    if not records:
        raise ValueError("No records provided for parallel processing.")

    cpu_total = os.cpu_count() or 2
    workers = max(1, min(int(worker_count or cpu_total), 16))
    resolved_batch_size = int(batch_size) if batch_size and batch_size > 0 else max(1, len(records) // (workers * 2) or 1)
    batches = _chunk_records(records, resolved_batch_size)

    bundle_meta = joblib.load(str(artifact_path))
    model_uid = bundle_meta["model_uid"]
    model_version = bundle_meta["version"]

    try:
        import psutil
        psutil.cpu_percent(interval=None)
    except Exception:
        psutil = None

    all_results: List[Dict[str, Any]] = []
    all_errors: List[Dict[str, Any]] = []

    start = time.perf_counter()
    ctx = mp.get_context("spawn")
    with ctx.Pool(processes=workers, initializer=_init_worker, initargs=(str(artifact_path),)) as pool:
        for batch_out in pool.map(_process_batch_worker, batches):
            all_results.extend(batch_out["results"])
            all_errors.extend(batch_out["errors"])

    elapsed = max(time.perf_counter() - start, 1e-6)
    all_results.sort(key=lambda r: r["record_index"])

    cpu_util = None
    if psutil is not None:
        try:
            cpu_util = round(float(psutil.cpu_percent(interval=0.1)), 2)
        except Exception:
            cpu_util = None

    processed = len(all_results)
    throughput = processed / elapsed

    return {
        "mode": "parallel",
        "model_uid": model_uid,
        "model_version": model_version,
        "total_records": len(records),
        "processed_records": processed,
        "worker_count": workers,
        "batch_size": resolved_batch_size,
        "num_batches": len(batches),
        "error_count": len(all_errors),
        "errors": all_errors[:20],
        "execution_time_sec": round(elapsed, 6),
        "throughput_records_per_sec": round(throughput, 2),
        "cpu_utilization_pct": cpu_util,
        "predictions": all_results,
    }
