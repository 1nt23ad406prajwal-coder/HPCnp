import os
import shutil
import uuid
from pathlib import Path
from typing import Optional
import numpy as np
import pandas as pd
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {".csv"}


def is_allowed_csv(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def save_uploaded_csv(file_storage, upload_dir: str | Path) -> tuple[str, str]:
    """Save an uploaded Flask FileStorage safely without overwriting previous files."""
    original_name = secure_filename(file_storage.filename or "")
    if not original_name or not is_allowed_csv(original_name):
        raise ValueError("Only valid .csv files with safe filenames are permitted.")

    upload_path = Path(upload_dir)
    upload_path.mkdir(parents=True, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex[:10]}_{original_name}"
    dest = upload_path / unique_name
    file_storage.save(str(dest))
    return original_name, str(dest)


def copy_local_csv(source_path: str | Path, upload_dir: str | Path) -> tuple[str, str]:
    src = Path(source_path)
    if not src.exists() or not is_allowed_csv(src.name):
        raise ValueError(f"Invalid CSV file path: {source_path}")
    upload_path = Path(upload_dir)
    upload_path.mkdir(parents=True, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex[:10]}_{secure_filename(src.name)}"
    dest = upload_path / unique_name
    shutil.copy2(str(src), str(dest))
    return src.name, str(dest)


def generate_synthetic_diabetes_csv(
    output_path: str | Path, n_samples: int = 800, seed: int = 42
) -> str:
    """
    Generate a 100% synthetic educational diabetes dataset (NO real patient data)
    for local initialization, testing, and demonstration when external datasets
    have not yet been manually uploaded.
    """
    rng = np.random.default_rng(seed)
    age = rng.integers(21, 80, size=n_samples)
    bmi = np.round(rng.normal(29.5, 6.2, size=n_samples).clip(16.0, 55.0), 1)
    fasting_glucose = np.round(rng.normal(112.0, 32.0, size=n_samples).clip(65.0, 260.0), 1)
    hba1c = np.round((fasting_glucose * 0.032 + rng.normal(2.2, 0.55, size=n_samples)).clip(4.2, 13.5), 2)
    systolic_bp = np.round(rng.normal(124.0, 16.0, size=n_samples).clip(85.0, 195.0), 0)
    insulin = np.round(rng.normal(115.0, 65.0, size=n_samples).clip(12.0, 420.0), 1)

    # Smooth probabilistic risk model for synthetic label generation
    logit = (
        -9.5
        + 0.042 * fasting_glucose
        + 0.72 * hba1c
        + 0.065 * bmi
        + 0.018 * age
        + 0.008 * systolic_bp
        + 0.0025 * insulin
        + rng.normal(0, 0.75, size=n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-logit))
    risk_outcome = (prob >= 0.5).astype(int)

    df = pd.DataFrame(
        {
            "Age": age,
            "FastingGlucose_mg_dL": fasting_glucose,
            "HbA1c_pct": hba1c,
            "BMI_kg_m2": bmi,
            "SystolicBP_mmHg": systolic_bp,
            "Insulin_uIU_mL": insulin,
            "DiabetesRiskOutcome": risk_outcome,
        }
    )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return str(out)
