from typing import Any, Dict, List
import numpy as np
import pandas as pd

from ml.evaluate import _get_transformed_feature_names, _unwrap_estimator


def _aggregate_shap_values(
    transformed_names: List[str],
    shap_vec: np.ndarray,
    feature_columns: List[str],
    categorical_cols: List[str],
    raw_input_row: Dict[str, Any],
) -> List[Dict[str, Any]]:
    agg = {col: 0.0 for col in feature_columns}
    for tname, val in zip(transformed_names, shap_vec):
        if tname in agg:
            agg[tname] += float(val)
        else:
            for cat in categorical_cols:
                if tname.startswith(f"{cat}_"):
                    agg[cat] += float(val)
                    break

    contributions = []
    for col in feature_columns:
        cval = round(float(agg[col]), 5)
        contributions.append(
            {
                "feature": col,
                "input_value": raw_input_row.get(col),
                "contribution": cval,
                "abs_contribution": round(abs(cval), 5),
                "direction": "positive" if cval >= 0 else "negative",
            }
        )
    contributions.sort(key=lambda x: x["abs_contribution"], reverse=True)
    return contributions


def explain_single_prediction(
    bundle: Dict[str, Any],
    input_df: pd.DataFrame,
    raw_input_row: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Generate individual prediction feature attributions using SHAP where supported,
    with a transparent perturbation fallback when SHAP is incompatible.
    Note: Feature contributions explain model sensitivity, not clinical causation.
    """
    pipeline = bundle["pipeline"]
    preprocessor = pipeline.named_steps["preprocessor"]
    classifier = _unwrap_estimator(pipeline.named_steps["classifier"])
    algorithm = bundle.get("algorithm", "")
    feature_columns = bundle["feature_columns"]
    numerical_cols = bundle.get("numerical_cols", [])
    categorical_cols = bundle.get("categorical_cols", [])
    classes = bundle.get("classes", [])
    bg_df = bundle.get("background_sample")

    X_trans = preprocessor.transform(input_df)
    transformed_names = _get_transformed_feature_names(
        preprocessor, numerical_cols, categorical_cols
    )
    pos_idx = 1 if len(classes) == 2 else 0

    try:
        import shap

        if algorithm in ("decision_tree", "random_forest", "gradient_boosting"):
            explainer = shap.TreeExplainer(classifier)
            shap_vals = explainer.shap_values(X_trans)
            if isinstance(shap_vals, list):
                vec = np.asarray(shap_vals[pos_idx][0], dtype=float)
                base_val = (
                    float(explainer.expected_value[pos_idx])
                    if isinstance(explainer.expected_value, (list, np.ndarray))
                    else float(explainer.expected_value)
                )
            elif getattr(shap_vals, "ndim", 0) == 3:
                vec = np.asarray(shap_vals[0, :, pos_idx], dtype=float)
                ev = np.asarray(explainer.expected_value, dtype=float).ravel()
                base_val = float(ev[pos_idx]) if len(ev) > pos_idx else float(ev[0])
            else:
                vec = np.asarray(shap_vals[0], dtype=float)
                ev = np.asarray(explainer.expected_value, dtype=float).ravel()
                base_val = float(ev[0])
            method = "SHAP TreeExplainer"

        elif algorithm == "logistic_regression" and bg_df is not None and len(bg_df) > 0:
            bg_trans = preprocessor.transform(bg_df)
            explainer = shap.LinearExplainer(classifier, bg_trans)
            shap_vals = explainer.shap_values(X_trans)
            if isinstance(shap_vals, list):
                vec = np.asarray(shap_vals[pos_idx][0], dtype=float)
            elif getattr(shap_vals, "ndim", 0) == 3:
                vec = np.asarray(shap_vals[0, :, pos_idx], dtype=float)
            else:
                vec = np.asarray(shap_vals[0], dtype=float)
            ev = np.asarray(explainer.expected_value, dtype=float).ravel()
            base_val = float(ev[0])
            method = "SHAP LinearExplainer"

        elif bg_df is not None and len(bg_df) > 0:
            bg_small = preprocessor.transform(bg_df.iloc[: min(25, len(bg_df))])

            def _predict_pos(arr):
                probs = classifier.predict_proba(arr)
                return probs[:, pos_idx] if probs.shape[1] > pos_idx else probs[:, 0]

            explainer = shap.KernelExplainer(_predict_pos, bg_small)
            shap_vals = explainer.shap_values(X_trans, nsamples=60, silent=True)
            vec = np.asarray(shap_vals[0], dtype=float).ravel()
            ev = np.asarray(explainer.expected_value, dtype=float).ravel()
            base_val = float(ev[0])
            method = "SHAP KernelExplainer"
        else:
            raise RuntimeError("No background sample available for SHAP.")

        contributions = _aggregate_shap_values(
            transformed_names, vec, feature_columns, categorical_cols, raw_input_row
        )
        return {
            "method": method,
            "base_value": round(base_val, 5),
            "contributions": contributions,
            "disclaimer": "Feature contributions show how model inputs shifted this mathematical prediction and do not prove medical causation.",
        }
    except Exception:
        # Supported fallback: baseline-replacement sensitivity attribution
        return _perturbation_fallback(bundle, input_df, raw_input_row, pos_idx)


def _perturbation_fallback(
    bundle: Dict[str, Any],
    input_df: pd.DataFrame,
    raw_input_row: Dict[str, Any],
    pos_idx: int,
) -> Dict[str, Any]:
    pipeline = bundle["pipeline"]
    feature_columns = bundle["feature_columns"]
    bg_df = bundle.get("background_sample")

    base_prob = float(pipeline.predict_proba(input_df)[0][pos_idx])
    contributions = []
    for col in feature_columns:
        perturbed = input_df.copy()
        if bg_df is not None and col in bg_df.columns:
            if pd.api.types.is_numeric_dtype(bg_df[col]):
                perturbed[col] = float(bg_df[col].median())
            else:
                perturbed[col] = bg_df[col].mode().iloc[0]
        else:
            perturbed[col] = np.nan
        new_prob = float(pipeline.predict_proba(perturbed)[0][pos_idx])
        diff = round(base_prob - new_prob, 5)
        contributions.append(
            {
                "feature": col,
                "input_value": raw_input_row.get(col),
                "contribution": diff,
                "abs_contribution": round(abs(diff), 5),
                "direction": "positive" if diff >= 0 else "negative",
            }
        )
    contributions.sort(key=lambda x: x["abs_contribution"], reverse=True)
    return {
        "method": "Baseline Sensitivity Attribution (SHAP Fallback)",
        "base_value": round(base_prob, 5),
        "contributions": contributions,
        "disclaimer": "Feature attributions reflect model sensitivity relative to training median/mode baselines, not clinical causation.",
    }
