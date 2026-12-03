from typing import Any, Dict, List, Optional
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score


def evaluate_classifier(
    pipeline,
    X_train,
    y_train,
    X_test,
    y_test,
    classes: List[str],
    feature_columns: List[str],
    numerical_cols: List[str],
    categorical_cols: List[str],
) -> Dict[str, Any]:
    """Compute genuine classification metrics, CV scores, ROC curve, and feature importance."""
    y_pred = pipeline.predict(X_test)
    is_binary = len(classes) == 2
    avg_mode = "binary" if is_binary else "weighted"

    accuracy = float(accuracy_score(y_test, y_pred))
    precision = float(precision_score(y_test, y_pred, average=avg_mode, zero_division=0))
    recall = float(recall_score(y_test, y_pred, average=avg_mode, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, average=avg_mode, zero_division=0))
    cm = confusion_matrix(y_test, y_pred).tolist()
    cls_report = classification_report(
        y_test, y_pred, target_names=classes, output_dict=True, zero_division=0
    )

    roc_auc: Optional[float] = None
    roc_curve_data: Dict[str, Any] = {}
    if hasattr(pipeline, "predict_proba"):
        try:
            y_prob = pipeline.predict_proba(X_test)
            if is_binary and y_prob.shape[1] >= 2:
                pos_probs = y_prob[:, 1]
                roc_auc = float(roc_auc_score(y_test, pos_probs))
                fpr, tpr, thresholds = roc_curve(y_test, pos_probs)
                # Downsample points slightly if huge, keeping endpoints
                step = max(1, len(fpr) // 50)
                fpr_s = [round(float(x), 4) for x in fpr[::step]]
                tpr_s = [round(float(x), 4) for x in tpr[::step]]
                if fpr_s[-1] != 1.0 or tpr_s[-1] != 1.0:
                    fpr_s.append(round(float(fpr[-1]), 4))
                    tpr_s.append(round(float(tpr[-1]), 4))
                roc_curve_data = {"fpr": fpr_s, "tpr": tpr_s}
            elif not is_binary:
                roc_auc = float(
                    roc_auc_score(y_test, y_prob, multi_class="ovr", average="weighted")
                )
        except Exception:
            roc_auc = None

    # Cross-validation F1 on training data
    cv_mean_f1 = None
    cv_std_f1 = None
    try:
        min_class_count = int(np.min(np.bincount(y_train)))
        n_splits = min(5, min_class_count)
        if n_splits >= 2:
            cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
            scores = cross_val_score(
                pipeline, X_train, y_train, cv=cv, scoring="f1" if is_binary else "f1_weighted"
            )
            cv_mean_f1 = round(float(np.mean(scores)), 4)
            cv_std_f1 = round(float(np.std(scores)), 4)
    except Exception:
        pass

    feature_importance = extract_global_feature_importance(
        pipeline, X_test, y_test, feature_columns, numerical_cols, categorical_cols
    )

    return {
        "accuracy": round(accuracy, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "cv_mean_f1": cv_mean_f1,
        "cv_std_f1": cv_std_f1,
        "confusion_matrix": cm,
        "roc_curve": roc_curve_data,
        "classification_report": cls_report,
        "feature_importance": feature_importance,
    }


def _unwrap_estimator(classifier):
    if hasattr(classifier, "calibrated_classifiers_") and classifier.calibrated_classifiers_:
        return classifier.calibrated_classifiers_[0].estimator
    return classifier


def _get_transformed_feature_names(
    preprocessor, numerical_cols: List[str], categorical_cols: List[str]
) -> List[str]:
    names: List[str] = []
    if numerical_cols:
        names.extend(numerical_cols)
    if categorical_cols:
        try:
            cat_encoder = preprocessor.named_transformers_["cat"].named_steps["encoder"]
            names.extend([str(n) for n in cat_encoder.get_feature_names_out(categorical_cols)])
        except Exception:
            names.extend(categorical_cols)
    return names


def _aggregate_importances_to_original(
    transformed_names: List[str],
    importances: np.ndarray,
    feature_columns: List[str],
    categorical_cols: List[str],
) -> List[Dict[str, Any]]:
    agg = {col: 0.0 for col in feature_columns}
    for name, val in zip(transformed_names, importances):
        if name in agg:
            agg[name] += float(abs(val))
        else:
            matched = False
            for cat in categorical_cols:
                if name.startswith(f"{cat}_"):
                    agg[cat] += float(abs(val))
                    matched = True
                    break
            if not matched and feature_columns:
                agg[name] = float(abs(val))

    total = sum(agg.values()) or 1.0
    result = [
        {
            "feature": k,
            "importance": round(v / total, 4),
            "raw_importance": round(v, 4),
        }
        for k, v in agg.items()
    ]
    result.sort(key=lambda x: x["importance"], reverse=True)
    return result


def extract_global_feature_importance(
    pipeline,
    X_test,
    y_test,
    feature_columns: List[str],
    numerical_cols: List[str],
    categorical_cols: List[str],
) -> List[Dict[str, Any]]:
    preprocessor = pipeline.named_steps["preprocessor"]
    classifier = _unwrap_estimator(pipeline.named_steps["classifier"])
    transformed_names = _get_transformed_feature_names(
        preprocessor, numerical_cols, categorical_cols
    )

    if hasattr(classifier, "feature_importances_"):
        importances = np.asarray(classifier.feature_importances_, dtype=float)
        return _aggregate_importances_to_original(
            transformed_names, importances, feature_columns, categorical_cols
        )
    if hasattr(classifier, "coef_"):
        coef = np.asarray(classifier.coef_, dtype=float)
        importances = np.mean(np.abs(coef), axis=0) if coef.ndim > 1 else np.abs(coef)
        return _aggregate_importances_to_original(
            transformed_names, importances, feature_columns, categorical_cols
        )

    # Permutation fallback for models without intrinsic importances (e.g., SVM, KNN)
    try:
        from sklearn.inspection import permutation_importance

        perm = permutation_importance(
            pipeline, X_test, y_test, n_repeats=5, random_state=42, scoring="f1_weighted"
        )
        importances = np.maximum(perm.importances_mean, 0.0)
        total = float(np.sum(importances)) or 1.0
        result = [
            {
                "feature": col,
                "importance": round(float(val) / total, 4),
                "raw_importance": round(float(val), 4),
            }
            for col, val in zip(feature_columns, importances)
        ]
        result.sort(key=lambda x: x["importance"], reverse=True)
        return result
    except Exception:
        return [{"feature": col, "importance": 0.0, "raw_importance": 0.0} for col in feature_columns]
