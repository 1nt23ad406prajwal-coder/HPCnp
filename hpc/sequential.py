import time
from pathlib import Path
from typing import Any, Dict, List
import joblib
import numpy as np
import pandas as pd

from ml.predict import _categorize_risk


def run_sequential_predictions(
    artifact_path: str | Path,
    records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Process prediction records sequentially (one by one) using the exact same
    trained Joblib pipeline and preprocessing for fair HPC benchmarking.
    """
    if not records:
        raise ValueError("No records provided for sequential processing.")

    bundle = joblib.load(str(artifact_path))
    pipeline = bundle["pipeline"]
    feature_columns: List[str] = bundle["feature_columns"]
    numerical_cols = set(bundle.get("numerical_cols", []))
    classes: List[str] = bundle["classes"]
    is_calibrated = bool(bundle.get("is_calibrated", False))
    threshold = float(bundle.get("decision_threshold", 0.5))
    has_proba = hasattr(pipeline, "predict_proba")

    results: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    start = time.perf_counter()
    for idx, rec in enumerate(records):
        try:
            row = {}
            for col in feature_columns:
                val = rec.get(col)
                if col in numerical_cols:
                    row[col] = float(val) if val is not None and val != "" else np.nan
                else:
                    row[col] = str(val) if val is not None else np.nan

            df = pd.DataFrame([row], columns=feature_columns)
            pred_idx = int(pipeline.predict(df)[0])
            pos_idx = 1 if len(classes) == 2 else pred_idx
            raw_prob = float(pipeline.predict_proba(df)[0][pos_idx]) if has_proba else None
            results.append(
                {
                    "record_index": idx,
                    "predicted_class": str(classes[pred_idx]),
                    "risk_category": _categorize_risk(
                        classes, pred_idx, raw_prob if is_calibrated else None, threshold=threshold
                    ),
                    "probability": round(raw_prob, 4) if (raw_prob is not None and is_calibrated) else None,
                }
            )
        except Exception as exc:
            errors.append({"record_index": idx, "error": str(exc)})

    elapsed = max(time.perf_counter() - start, 1e-6)
    processed = len(results)
    throughput = processed / elapsed

    return {
        "mode": "sequential",
        "model_uid": bundle["model_uid"],
        "model_version": bundle["version"],
        "total_records": len(records),
        "processed_records": processed,
        "error_count": len(errors),
        "errors": errors[:20],
        "execution_time_sec": round(elapsed, 6),
        "throughput_records_per_sec": round(throughput, 2),
        "predictions": results,
    }
