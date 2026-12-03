import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd

from hpc.parallel import run_parallel_predictions
from hpc.sequential import run_sequential_predictions


def load_records_for_benchmark(
    csv_path: str | Path,
    feature_columns: List[str],
    target_records: int,
) -> List[Dict[str, Any]]:
    """
    Build a reproducible list of records of exact length `target_records` from the
    active dataset CSV (repeating rows deterministically if target_records > len(df))
    so sequential and parallel runs evaluate identical workloads.
    """
    df = pd.read_csv(csv_path)
    available = [c for c in feature_columns if c in df.columns]
    if len(available) != len(feature_columns):
        missing = set(feature_columns) - set(available)
        raise ValueError(f"Dataset CSV missing required feature columns: {missing}")

    sub = df[feature_columns]
    base_records = sub.to_dict(orient="records")
    if not base_records:
        raise ValueError("Dataset contains no records to benchmark.")

    if target_records <= len(base_records):
        return base_records[:target_records]

    repeated: List[Dict[str, Any]] = []
    while len(repeated) < target_records:
        remaining = target_records - len(repeated)
        repeated.extend(base_records[:remaining])
    return repeated


def run_hpc_benchmark(
    artifact_path: str | Path,
    records: List[Dict[str, Any]],
    worker_count: Optional[int] = None,
    batch_size: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Run sequential and parallel processing on identical records and compute
    speedup, parallel efficiency, and throughput.
    """
    workers = max(1, min(int(worker_count or (os.cpu_count() or 4)), 16))
    seq = run_sequential_predictions(artifact_path, records)
    par = run_parallel_predictions(
        artifact_path, records, worker_count=workers, batch_size=batch_size
    )

    seq_time = seq["execution_time_sec"]
    par_time = par["execution_time_sec"]
    speedup = round(seq_time / par_time, 4) if par_time > 0 else 0.0
    efficiency_pct = round((speedup / workers) * 100.0, 2) if workers > 0 else 0.0

    overhead_note = (
        "Local parallel processing inspired by HPC principles using Python Multiprocessing. "
        "Note: For small record counts, process spawn and IPC serialization overhead can make "
        "parallel execution slower than sequential execution; parallel speedup emerges on larger batch workloads."
    )

    return {
        "total_records": len(records),
        "worker_count": workers,
        "batch_size": par["batch_size"],
        "model_uid": seq["model_uid"],
        "model_version": seq["model_version"],
        "sequential_time_sec": seq_time,
        "parallel_time_sec": par_time,
        "sequential_throughput": seq["throughput_records_per_sec"],
        "parallel_throughput": par["throughput_records_per_sec"],
        "speedup": speedup,
        "efficiency_pct": efficiency_pct,
        "cpu_utilization_pct": par["cpu_utilization_pct"],
        "results_match": (
            [r["predicted_class"] for r in seq["predictions"]]
            == [r["predicted_class"] for r in par["predictions"]]
        ),
        "notes": overhead_note,
    }
