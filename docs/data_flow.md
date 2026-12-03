# Data Flow Documentation

```mermaid
flowchart LR
    CSV["User CSV Upload"] --> VAL["dataset_validator.py<br/>Schema, Types, Missing, Duplicates"]
    VAL --> CFG["User Confirms Target & Features"]
    CFG --> PREP["preprocessing.py<br/>Stratified Split + ColumnTransformer"]
    PREP --> TRAIN["train_model.py<br/>6 Classifiers + Calibration"]
    TRAIN --> REG["model_registry.py<br/>Versioned Joblib + ModelMetrics"]
    LAB["Patient Lab Parameters"] --> PRED["predict.py + explain.py<br/>Dynamic Inference + SHAP"]
    REG --> PRED
    PRED --> PDF["report_generator.py<br/>ReportLab PDF"]
```

## Dynamic Dataset Replacement Flow

1. User uploads a new CSV or replaces an existing dataset (`POST /api/datasets/upload`).
2. `inspect_csv_dataset()` inspects rows, columns, dtypes, missing counts, duplicates, and candidate targets without silently altering values.
3. User confirms `target_column` and `feature_columns` (`POST /api/datasets/<id>/configure`).
4. `train_and_evaluate_models()` builds a fresh `ColumnTransformer` matching the configured numerical/categorical columns and persists new versioned `.joblib` artifacts without overwriting previous models.
5. Prediction forms query `GET /api/models/<id>/features` and dynamically render inputs matching the active model's exact schema.
