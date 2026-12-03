import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from ml.evaluate import evaluate_classifier
from ml.preprocessing import PREPROCESSING_VERSION, build_preprocessor, prepare_training_data

SUPPORTED_ALGORITHMS = {
    "logistic_regression": {
        "display_name": "Logistic Regression",
        "factory": lambda: LogisticRegression(max_iter=1000, random_state=42),
        "natively_calibrated": True,
    },
    "decision_tree": {
        "display_name": "Decision Tree",
        "factory": lambda: DecisionTreeClassifier(max_depth=6, min_samples_leaf=4, random_state=42),
        "natively_calibrated": False,
    },
    "random_forest": {
        "display_name": "Random Forest",
        "factory": lambda: RandomForestClassifier(
            n_estimators=150, max_depth=10, random_state=42, n_jobs=1
        ),
        "natively_calibrated": False,
    },
    "svm": {
        "display_name": "Support Vector Machine",
        "factory": lambda: SVC(kernel="rbf", probability=True, random_state=42),
        "natively_calibrated": False,
    },
    "knn": {
        "display_name": "K-Nearest Neighbors",
        "factory": lambda: KNeighborsClassifier(n_neighbors=7),
        "natively_calibrated": False,
    },
    "gradient_boosting": {
        "display_name": "Gradient Boosting",
        "factory": lambda: GradientBoostingClassifier(
            n_estimators=120, learning_rate=0.08, max_depth=3, random_state=42
        ),
        "natively_calibrated": False,
    },
}


def _selection_composite_score(metrics: Dict[str, Any]) -> float:
    """
    Select best model using F1, ROC-AUC, Recall, and CV F1 — never accuracy alone.
    """
    f1 = metrics.get("f1_score") or 0.0
    roc_auc = metrics.get("roc_auc")
    recall = metrics.get("recall") or 0.0
    cv_f1 = metrics.get("cv_mean_f1")
    auc_part = roc_auc if roc_auc is not None else f1
    cv_part = cv_f1 if cv_f1 is not None else f1
    return 0.35 * f1 + 0.30 * auc_part + 0.20 * cv_part + 0.15 * recall


def train_and_evaluate_models(
    dataset_id: int,
    dataset_version: str,
    file_path: str,
    target_column: str,
    feature_columns: List[str],
    feature_metadata: Dict[str, Any],
    model_storage_dir: str | Path,
    algorithms: Optional[List[str]] = None,
    test_size: float = 0.2,
    calibrate: bool = True,
    drop_duplicates: bool = False,
    positive_label: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Train selected (or all 6) classification algorithms, evaluate each on held-out
    stratified test data, save versioned Joblib artifacts without overwriting prior
    models, and identify the top-performing model by composite validation metrics.
    """
    selected_algos = algorithms or list(SUPPORTED_ALGORITHMS.keys())
    unknown = [a for a in selected_algos if a not in SUPPORTED_ALGORITHMS]
    if unknown:
        raise ValueError(f"Unsupported algorithm(s): {unknown}")

    prep_data = prepare_training_data(
        file_path=file_path,
        target_column=target_column,
        feature_columns=feature_columns,
        test_size=test_size,
        drop_duplicates=drop_duplicates,
    )

    X_train = prep_data["X_train"]
    X_test = prep_data["X_test"]
    y_train = prep_data["y_train"]
    y_test = prep_data["y_test"]
    classes = prep_data["classes"]
    numerical_cols = prep_data["numerical_cols"]
    categorical_cols = prep_data["categorical_cols"]

    min_train_class_count = int(np.min(np.bincount(y_train)))
    can_calibrate = calibrate and min_train_class_count >= 9

    storage_dir = Path(model_storage_dir)
    storage_dir.mkdir(parents=True, exist_ok=True)
    version_stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    # Background sample (up to 100 rows from X_train) stored for SHAP Kernel/Linear explainers
    bg_sample = X_train.sample(n=min(100, len(X_train)), random_state=42)

    trained_results: List[Dict[str, Any]] = []
    for algo_key in selected_algos:
        spec = SUPPORTED_ALGORITHMS[algo_key]
        preprocessor = build_preprocessor(numerical_cols, categorical_cols)
        base_est = spec["factory"]()

        if can_calibrate and not spec["natively_calibrated"]:
            classifier = CalibratedClassifierCV(estimator=base_est, cv=3, method="sigmoid")
            is_calibrated = True
        else:
            classifier = base_est
            is_calibrated = spec["natively_calibrated"] or (can_calibrate and algo_key == "logistic_regression")

        pipeline = Pipeline(
            steps=[
                ("preprocessor", preprocessor),
                ("classifier", classifier),
            ]
        )
        pipeline.fit(X_train, y_train)

        metrics = evaluate_classifier(
            pipeline=pipeline,
            X_train=X_train,
            y_train=y_train,
            X_test=X_test,
            y_test=y_test,
            classes=classes,
            feature_columns=feature_columns,
            numerical_cols=numerical_cols,
            categorical_cols=categorical_cols,
        )
        composite = round(_selection_composite_score(metrics), 4)
        metrics["composite_score"] = composite

        model_uid = f"MDL-{algo_key[:4].upper()}-{uuid.uuid4().hex[:6].upper()}"
        version = f"v{version_stamp}"
        artifact_filename = f"{model_uid}_{version}.joblib"
        artifact_path = str(storage_dir / artifact_filename)

        artifact_bundle = {
            "model_uid": model_uid,
            "name": spec["display_name"],
            "algorithm": algo_key,
            "version": version,
            "dataset_id": dataset_id,
            "dataset_version": dataset_version,
            "target_column": target_column,
            "positive_label": positive_label or (classes[1] if len(classes) == 2 else classes[-1]),
            "classes": classes,
            "feature_columns": feature_columns,
            "numerical_cols": numerical_cols,
            "categorical_cols": categorical_cols,
            "feature_metadata": feature_metadata,
            "preprocessing_version": PREPROCESSING_VERSION,
            "is_calibrated": is_calibrated,
            "decision_threshold": 0.5,
            "pipeline": pipeline,
            "background_sample": bg_sample,
            "metrics": metrics,
            "training_config": {
                "test_size": test_size,
                "calibrated": is_calibrated,
                "drop_duplicates": drop_duplicates,
                "rows_used": prep_data["rows_used"],
                "rows_dropped_missing_target": prep_data["rows_dropped_missing_target"],
                "outlier_summary": prep_data["outlier_summary"],
            },
        }
        joblib.dump(artifact_bundle, artifact_path)

        trained_results.append(
            {
                "model_uid": model_uid,
                "name": spec["display_name"],
                "algorithm": algo_key,
                "version": version,
                "dataset_id": dataset_id,
                "dataset_version": dataset_version,
                "target_column": target_column,
                "feature_columns": feature_columns,
                "feature_metadata": feature_metadata,
                "preprocessing_version": PREPROCESSING_VERSION,
                "artifact_path": artifact_path,
                "is_calibrated": is_calibrated,
                "metrics": metrics,
                "training_config": artifact_bundle["training_config"],
            }
        )

    trained_results.sort(key=lambda r: r["metrics"]["composite_score"], reverse=True)
    best_model_uid = trained_results[0]["model_uid"] if trained_results else None

    return {
        "best_model_uid": best_model_uid,
        "models": trained_results,
        "preprocessing_summary": {
            "rows_initial": prep_data["rows_initial"],
            "rows_used": prep_data["rows_used"],
            "rows_dropped_missing_target": prep_data["rows_dropped_missing_target"],
            "duplicates_removed": prep_data["duplicates_removed"],
            "classes": classes,
            "numerical_cols": numerical_cols,
            "categorical_cols": categorical_cols,
            "outlier_summary": prep_data["outlier_summary"],
        },
    }
