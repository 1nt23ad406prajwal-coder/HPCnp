from pathlib import Path
from typing import Any, Dict, List
import numpy as np
import pandas as pd


COMMON_TARGET_HINTS = {
    "outcome",
    "diabetes",
    "diabetes_binary",
    "diabetes_012",
    "target",
    "label",
    "class",
    "readmitted",
    "diagnosis",
    "status",
    "risk",
}


def inspect_csv_dataset(file_path: str | Path, preview_rows: int = 10) -> Dict[str, Any]:
    """
    Inspect a CSV dataset without modifying or silently imputing/deleting values.
    Returns structure, column types, missingness, duplicates, invalid values,
    summary statistics, and candidate target columns.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")

    df = pd.read_csv(path)
    if df.empty or len(df.columns) < 2:
        raise ValueError("Dataset must contain at least 1 row and 2 columns (features + target).")

    # Clean whitespace in column names only for inspection check; keep original column names intact
    columns = [str(c) for c in df.columns.tolist()]
    if len(set(columns)) != len(columns):
        raise ValueError("Dataset contains duplicate column names.")

    numerical_columns: List[str] = []
    categorical_columns: List[str] = []
    column_details: List[Dict[str, Any]] = []
    invalid_values: List[Dict[str, Any]] = []
    potential_targets: List[Dict[str, Any]] = []

    duplicate_count = int(df.duplicated().sum())
    total_missing = int(df.isna().sum().sum())

    for col in columns:
        series = df[col]
        missing_count = int(series.isna().sum())
        missing_pct = round((missing_count / len(df)) * 100.0, 2)
        unique_count = int(series.dropna().nunique())

        is_numeric = bool(pd.api.types.is_numeric_dtype(series))
        col_type = "numerical" if is_numeric else "categorical"
        if is_numeric:
            numerical_columns.append(col)
        else:
            categorical_columns.append(col)

        detail: Dict[str, Any] = {
            "name": col,
            "dtype": str(series.dtype),
            "inferred_type": col_type,
            "missing_count": missing_count,
            "missing_pct": missing_pct,
            "unique_count": unique_count,
        }

        if is_numeric:
            non_na = series.dropna()
            inf_count = int(np.isinf(non_na).sum()) if len(non_na) > 0 else 0
            if inf_count > 0:
                invalid_values.append(
                    {"column": col, "issue": "infinite_values", "count": inf_count}
                )
            finite_vals = non_na[np.isfinite(non_na)] if len(non_na) > 0 else non_na
            if len(finite_vals) > 0:
                detail["min"] = round(float(finite_vals.min()), 4)
                detail["max"] = round(float(finite_vals.max()), 4)
                detail["mean"] = round(float(finite_vals.mean()), 4)
                detail["std"] = round(float(finite_vals.std(ddof=0)), 4)
                detail["median"] = round(float(finite_vals.median()), 4)
                zero_count = int((finite_vals == 0).sum())
                neg_count = int((finite_vals < 0).sum())
                detail["zero_count"] = zero_count
                detail["negative_count"] = neg_count
                if neg_count > 0 and any(
                    kw in col.lower()
                    for kw in ("glucose", "bmi", "insulin", "age", "hba1c", "pressure", "thickness")
                ):
                    invalid_values.append(
                        {
                            "column": col,
                            "issue": "negative_physiological_measurement",
                            "count": neg_count,
                        }
                    )
        else:
            top_vals = series.dropna().astype(str).value_counts().head(5).to_dict()
            detail["top_values"] = {str(k): int(v) for k, v in top_vals.items()}
            # Check if string column looks mostly numeric (mixed invalid strings)
            coerced = pd.to_numeric(series.dropna(), errors="coerce")
            numeric_ratio = float(coerced.notna().mean()) if len(series.dropna()) > 0 else 0.0
            if 0.5 < numeric_ratio < 1.0:
                bad_count = int(coerced.isna().sum())
                invalid_values.append(
                    {
                        "column": col,
                        "issue": "non_numeric_entries_in_numeric_like_column",
                        "count": bad_count,
                    }
                )

        if unique_count <= 1:
            invalid_values.append(
                {"column": col, "issue": "constant_or_empty_column", "count": len(df)}
            )

        column_details.append(detail)

        # Target suitability heuristic
        if 2 <= unique_count <= 10:
            score = 1
            if col.lower() in COMMON_TARGET_HINTS:
                score += 3
            if unique_count == 2:
                score += 1
            potential_targets.append(
                {
                    "column": col,
                    "unique_count": unique_count,
                    "classes": [str(x) for x in series.dropna().unique().tolist()[:10]],
                    "confidence_score": score,
                }
            )

    potential_targets.sort(key=lambda x: x["confidence_score"], reverse=True)

    # Preview rows converted safely for JSON
    preview_df = df.head(preview_rows).replace({np.nan: None})
    preview = preview_df.to_dict(orient="records")

    warnings: List[str] = []
    if total_missing > 0:
        warnings.append(
            f"Detected {total_missing} missing cell(s). Missing values are preserved and will be handled transparently during preprocessing."
        )
    if duplicate_count > 0:
        warnings.append(
            f"Detected {duplicate_count} duplicate row(s). Original records are preserved unless explicitly deduplicated during training."
        )
    if invalid_values:
        warnings.append(
            f"Detected {len(invalid_values)} column data-quality warning(s). Review before training."
        )

    return {
        "file_size_bytes": path.stat().st_size,
        "num_rows": int(len(df)),
        "num_columns": int(len(columns)),
        "columns": columns,
        "numerical_columns": numerical_columns,
        "categorical_columns": categorical_columns,
        "missing_values_total": total_missing,
        "duplicate_records": duplicate_count,
        "invalid_values": invalid_values,
        "potential_targets": potential_targets,
        "column_details": column_details,
        "preview": preview,
        "warnings": warnings,
        "is_valid": len(potential_targets) > 0 and len(df) >= 20,
    }


def validate_feature_configuration(
    file_path: str | Path,
    target_column: str,
    feature_columns: List[str],
) -> Dict[str, Any]:
    """Validate user-selected target and feature columns against actual CSV."""
    df = pd.read_csv(file_path)
    cols = set(df.columns.tolist())

    if target_column not in cols:
        raise ValueError(f"Target column '{target_column}' does not exist in dataset.")
    if not feature_columns:
        raise ValueError("At least one input feature column must be selected.")
    missing_features = [c for c in feature_columns if c not in cols]
    if missing_features:
        raise ValueError(f"Selected feature columns not found in dataset: {missing_features}")
    if target_column in feature_columns:
        raise ValueError("Target column cannot also be selected as an input feature.")

    target_series = df[target_column].dropna()
    unique_classes = target_series.unique().tolist()
    if len(unique_classes) < 2:
        raise ValueError(
            f"Target column '{target_column}' must have at least 2 distinct classes; found {len(unique_classes)}."
        )
    if len(unique_classes) > 20:
        raise ValueError(
            f"Target column '{target_column}' has {len(unique_classes)} unique values, which is too high for classification."
        )

    class_counts = target_series.value_counts().to_dict()
    min_class_count = min(class_counts.values())
    if min_class_count < 2:
        raise ValueError(
            f"Each target class must have at least 2 samples for stratified splitting. Class counts: {class_counts}"
        )

    feature_meta = {}
    for col in feature_columns:
        s = df[col]
        is_num = bool(pd.api.types.is_numeric_dtype(s))
        entry = {
            "data_type": "numerical" if is_num else "categorical",
            "missing_count": int(s.isna().sum()),
        }
        if is_num:
            non_na = s.dropna()
            non_na = non_na[np.isfinite(non_na)] if len(non_na) > 0 else non_na
            if len(non_na) > 0:
                entry["min_val"] = float(non_na.min())
                entry["max_val"] = float(non_na.max())
                entry["mean_val"] = float(non_na.mean())
        else:
            entry["categories"] = [str(x) for x in s.dropna().unique().tolist()[:50]]
        feature_meta[col] = entry

    return {
        "target_column": target_column,
        "classes": [str(c) for c in unique_classes],
        "class_distribution": {str(k): int(v) for k, v in class_counts.items()},
        "feature_columns": feature_columns,
        "feature_metadata": feature_meta,
    }
