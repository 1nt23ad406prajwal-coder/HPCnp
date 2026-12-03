from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler

PREPROCESSING_VERSION = "1.0.0"


def infer_column_types(df: pd.DataFrame, feature_columns: List[str]) -> Tuple[List[str], List[str]]:
    numerical_cols: List[str] = []
    categorical_cols: List[str] = []
    for col in feature_columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            numerical_cols.append(col)
        else:
            categorical_cols.append(col)
    return numerical_cols, categorical_cols


def build_preprocessor(
    numerical_cols: List[str], categorical_cols: List[str]
) -> ColumnTransformer:
    transformers = []
    if numerical_cols:
        num_pipeline = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        transformers.append(("num", num_pipeline, numerical_cols))
    if categorical_cols:
        cat_pipeline = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
            ]
        )
        transformers.append(("cat", cat_pipeline, categorical_cols))
    return ColumnTransformer(transformers=transformers, remainder="drop")


def compute_outlier_summary(df: pd.DataFrame, numerical_cols: List[str]) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    for col in numerical_cols:
        s = df[col].dropna()
        s = s[np.isfinite(s)] if len(s) > 0 else s
        if len(s) < 4:
            continue
        q1 = float(s.quantile(0.25))
        q3 = float(s.quantile(0.75))
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outlier_count = int(((s < lower) | (s > upper)).sum())
        summary[col] = {
            "q1": round(q1, 4),
            "q3": round(q3, 4),
            "iqr": round(iqr, 4),
            "lower_bound": round(lower, 4),
            "upper_bound": round(upper, 4),
            "outlier_count": outlier_count,
        }
    return summary


def prepare_training_data(
    file_path: str,
    target_column: str,
    feature_columns: List[str],
    test_size: float = 0.2,
    random_state: int = 42,
    drop_duplicates: bool = False,
) -> Dict[str, Any]:
    """
    Load CSV, validate target/features, split BEFORE fitting any preprocessor
    to strictly prevent data leakage.
    """
    df = pd.read_csv(file_path)
    missing_cols = [c for c in [target_column, *feature_columns] if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Columns missing from dataset: {missing_cols}")

    rows_initial = len(df)
    # Drop rows only if target is missing (supervised learning cannot train without label)
    df = df.dropna(subset=[target_column]).copy()
    rows_dropped_missing_target = rows_initial - len(df)

    duplicates_removed = 0
    if drop_duplicates:
        before = len(df)
        df = df.drop_duplicates(subset=[*feature_columns, target_column]).copy()
        duplicates_removed = before - len(df)

    X = df[feature_columns].copy()
    # Replace infinities with NaN so imputer handles them safely
    X = X.replace([np.inf, -np.inf], np.nan)

    y_raw = df[target_column]
    label_encoder = LabelEncoder()
    y = label_encoder.fit_transform(y_raw.astype(str))
    classes = [str(c) for c in label_encoder.classes_]

    if len(classes) < 2:
        raise ValueError("Target column must contain at least 2 distinct classes.")

    numerical_cols, categorical_cols = infer_column_types(X, feature_columns)
    outlier_summary = compute_outlier_summary(X, numerical_cols)

    # Stratified split for classification
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=y,
    )

    return {
        "X_train": X_train,
        "X_test": X_test,
        "y_train": y_train,
        "y_test": y_test,
        "label_encoder": label_encoder,
        "classes": classes,
        "numerical_cols": numerical_cols,
        "categorical_cols": categorical_cols,
        "outlier_summary": outlier_summary,
        "rows_initial": rows_initial,
        "rows_used": len(df),
        "rows_dropped_missing_target": rows_dropped_missing_target,
        "duplicates_removed": duplicates_removed,
    }
