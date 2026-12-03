import pandas as pd
from ml.dataset_manager import generate_synthetic_diabetes_csv
from ml.dataset_validator import validate_feature_configuration
from ml.predict import predict_single
from ml.train_model import train_and_evaluate_models


def test_train_evaluate_predict_and_shap_on_dynamic_schema(tmp_path):
    csv_path = tmp_path / "custom_diabetes.csv"
    generate_synthetic_diabetes_csv(csv_path, n_samples=120, seed=11)

    features = ["Age", "FastingGlucose_mg_dL", "HbA1c_pct", "BMI_kg_m2"]
    cfg = validate_feature_configuration(csv_path, "DiabetesRiskOutcome", features)

    res = train_and_evaluate_models(
        dataset_id=1,
        dataset_version="1.0",
        file_path=str(csv_path),
        target_column="DiabetesRiskOutcome",
        feature_columns=features,
        feature_metadata=cfg["feature_metadata"],
        model_storage_dir=tmp_path / "models",
        algorithms=["logistic_regression", "random_forest"],
    )

    assert len(res["models"]) == 2
    assert res["best_model_uid"] is not None

    for m in res["models"]:
        metrics = m["metrics"]
        assert 0.0 <= metrics["accuracy"] <= 1.0
        assert 0.0 <= metrics["f1_score"] <= 1.0
        assert len(metrics["confusion_matrix"]) == 2

    best = res["models"][0]
    pred = predict_single(
        best["artifact_path"],
        {"Age": 52, "FastingGlucose_mg_dL": 158, "HbA1c_pct": 7.4, "BMI_kg_m2": 33.1},
        include_explanation=True,
    )
    assert pred["predicted_class"] in ("0", "1")
    assert pred["explanation"] is not None
    assert len(pred["explanation"]["contributions"]) == 4


def test_categorical_plus_numeric_schema_supported(tmp_path):
    csv_path = tmp_path / "mixed_schema.csv"
    df = pd.DataFrame(
        {
            "A1C_Val": [5.1, 7.8, 5.4, 8.2, 6.0, 7.5] * 10,
            "ActivityLevel": ["High", "Low", "High", "Low", "Moderate", "Low"] * 10,
            "DiagClass": ["No", "Yes", "No", "Yes", "No", "Yes"] * 10,
        }
    )
    df.to_csv(csv_path, index=False)
    features = ["A1C_Val", "ActivityLevel"]
    cfg = validate_feature_configuration(csv_path, "DiagClass", features)

    res = train_and_evaluate_models(
        dataset_id=2,
        dataset_version="1.0",
        file_path=str(csv_path),
        target_column="DiagClass",
        feature_columns=features,
        feature_metadata=cfg["feature_metadata"],
        model_storage_dir=tmp_path / "models_mixed",
        algorithms=["decision_tree"],
    )
    model = res["models"][0]
    pred = predict_single(
        model["artifact_path"],
        {"A1C_Val": 7.9, "ActivityLevel": "Low"},
        include_explanation=True,
    )
    assert pred["predicted_class"] in ("No", "Yes")
    assert len(pred["explanation"]["contributions"]) == 2
