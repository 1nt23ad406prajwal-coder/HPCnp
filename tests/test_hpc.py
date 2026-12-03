from hpc.benchmark import load_records_for_benchmark, run_hpc_benchmark
from hpc.parallel import run_parallel_predictions
from hpc.sequential import run_sequential_predictions
from ml.dataset_manager import generate_synthetic_diabetes_csv
from ml.dataset_validator import validate_feature_configuration
from ml.train_model import train_and_evaluate_models


def test_sequential_parallel_and_benchmark_consistency(tmp_path):
    csv_path = tmp_path / "hpc_synth.csv"
    generate_synthetic_diabetes_csv(csv_path, n_samples=100, seed=3)
    features = ["Age", "FastingGlucose_mg_dL", "HbA1c_pct", "BMI_kg_m2"]
    cfg = validate_feature_configuration(csv_path, "DiabetesRiskOutcome", features)

    train_res = train_and_evaluate_models(
        dataset_id=1,
        dataset_version="1.0",
        file_path=str(csv_path),
        target_column="DiabetesRiskOutcome",
        feature_columns=features,
        feature_metadata=cfg["feature_metadata"],
        model_storage_dir=tmp_path / "hpc_models",
        algorithms=["logistic_regression"],
    )
    artifact = train_res["models"][0]["artifact_path"]
    records = load_records_for_benchmark(csv_path, features, target_records=60)

    seq = run_sequential_predictions(artifact, records)
    par = run_parallel_predictions(artifact, records, worker_count=2, batch_size=15)
    assert seq["processed_records"] == 60
    assert par["processed_records"] == 60
    assert [p["predicted_class"] for p in seq["predictions"]] == [
        p["predicted_class"] for p in par["predictions"]
    ]

    bench = run_hpc_benchmark(artifact, records, worker_count=2, batch_size=15)
    assert bench["total_records"] == 60
    assert bench["results_match"] is True
    assert bench["speedup"] > 0
