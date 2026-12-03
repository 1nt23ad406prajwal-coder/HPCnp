import pandas as pd
import pytest
from ml.dataset_manager import generate_synthetic_diabetes_csv
from ml.dataset_validator import inspect_csv_dataset, validate_feature_configuration


def test_inspect_different_csv_structures_and_missing_values(tmp_path):
    # Dataset 1: Custom schema A with missing values & duplicate row (must not be silently mutated)
    csv_a = tmp_path / "schema_a.csv"
    df_a = pd.DataFrame(
        {
            "Marker_X": [10.0, 20.0, None, 40.0, 10.0] * 6,
            "Marker_Cat": ["Low", "High", "Low", "Medium", "Low"] * 6,
            "RiskLabel": [0, 1, 0, 1, 0] * 6,
        }
    )
    df_a.to_csv(csv_a, index=False)

    report = inspect_csv_dataset(csv_a)
    assert report["num_rows"] == 30
    assert report["num_columns"] == 3
    assert "Marker_X" in report["numerical_columns"]
    assert "Marker_Cat" in report["categorical_columns"]
    assert report["missing_values_total"] == 6
    assert report["duplicate_records"] > 0
    assert any(t["column"] == "RiskLabel" for t in report["potential_targets"])


def test_feature_configuration_validation(tmp_path):
    csv_path = tmp_path / "synth.csv"
    generate_synthetic_diabetes_csv(csv_path, n_samples=60, seed=7)

    cfg = validate_feature_configuration(
        csv_path,
        target_column="DiabetesRiskOutcome",
        feature_columns=["Age", "FastingGlucose_mg_dL", "HbA1c_pct"],
    )
    assert cfg["target_column"] == "DiabetesRiskOutcome"
    assert len(cfg["classes"]) == 2

    with pytest.raises(ValueError):
        validate_feature_configuration(
            csv_path,
            target_column="DiabetesRiskOutcome",
            feature_columns=["DiabetesRiskOutcome", "Age"],
        )
