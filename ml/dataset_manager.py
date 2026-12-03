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


def generate_pima_compatible_diabetes_csv(
    output_path: str | Path, n_samples: int = 768, seed: int = 101
) -> str:
    """
    Generate a synthetic Pima-compatible 8-feature diabetes screening CSV
    for multi-dataset testing and schema switching.
    """
    rng = np.random.default_rng(seed)
    pregnancies = rng.integers(0, 14, size=n_samples)
    glucose = np.round(rng.normal(121.0, 31.0, size=n_samples).clip(55.0, 210.0), 0)
    blood_pressure = np.round(rng.normal(72.0, 12.0, size=n_samples).clip(40.0, 122.0), 0)
    skin_thickness = np.round(rng.normal(28.0, 9.5, size=n_samples).clip(7.0, 60.0), 0)
    insulin = np.round(rng.normal(135.0, 85.0, size=n_samples).clip(14.0, 600.0), 0)
    bmi = np.round(rng.normal(32.0, 6.8, size=n_samples).clip(18.0, 56.0), 1)
    dpf = np.round(rng.gamma(2.2, 0.22, size=n_samples).clip(0.08, 2.3), 3)
    age = rng.integers(21, 75, size=n_samples)

    logit = (
        -8.4
        + 0.036 * glucose
        + 0.082 * bmi
        + 0.11 * pregnancies
        + 0.85 * dpf
        + 0.021 * age
        + 0.002 * insulin
        + rng.normal(0, 0.7, size=n_samples)
    )
    outcome = (1.0 / (1.0 + np.exp(-logit)) >= 0.5).astype(int)

    df = pd.DataFrame(
        {
            "Pregnancies": pregnancies,
            "Glucose": glucose,
            "BloodPressure": blood_pressure,
            "SkinThickness": skin_thickness,
            "Insulin": insulin,
            "BMI": bmi,
            "DiabetesPedigreeFunction": dpf,
            "Age": age,
            "Outcome": outcome,
        }
    )
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return str(out)


def generate_lifestyle_health_indicators_csv(
    output_path: str | Path, n_samples: int = 1000, seed: int = 202
) -> str:
    """
    Generate a mixed numerical + categorical lifestyle & health-indicators
    diabetes screening CSV (CDC-style schema) for dynamic pipeline training.
    """
    rng = np.random.default_rng(seed)
    bmi = np.round(rng.normal(28.8, 6.0, size=n_samples).clip(17.0, 54.0), 1)
    fasting_glucose = np.round(rng.normal(108.0, 29.0, size=n_samples).clip(68.0, 250.0), 1)
    high_bp = rng.choice(["No", "Yes"], size=n_samples, p=[0.6, 0.4])
    high_chol = rng.choice(["No", "Yes"], size=n_samples, p=[0.62, 0.38])
    phys_activity = rng.choice(["Active", "Sedentary"], size=n_samples, p=[0.68, 0.32])
    smoker = rng.choice(["No", "Yes"], size=n_samples, p=[0.74, 0.26])
    age_group = rng.choice(["18-34", "35-49", "50-64", "65+"], size=n_samples, p=[0.22, 0.30, 0.28, 0.20])
    gen_hlth = rng.integers(1, 6, size=n_samples)

    age_boost = np.select(
        [age_group == "35-49", age_group == "50-64", age_group == "65+"],
        [0.4, 0.9, 1.3],
        default=0.0,
    )
    logit = (
        -7.2
        + 0.038 * fasting_glucose
        + 0.075 * bmi
        + 0.85 * (high_bp == "Yes")
        + 0.65 * (high_chol == "Yes")
        + 0.55 * (phys_activity == "Sedentary")
        + 0.25 * gen_hlth
        + age_boost
        + rng.normal(0, 0.65, size=n_samples)
    )
    diabetes_binary = (1.0 / (1.0 + np.exp(-logit)) >= 0.5).astype(int)

    df = pd.DataFrame(
        {
            "FastingGlucose": fasting_glucose,
            "BMI": bmi,
            "HighBP": high_bp,
            "HighChol": high_chol,
            "PhysActivity": phys_activity,
            "Smoker": smoker,
            "AgeGroup": age_group,
            "GenHlth_Score": gen_hlth,
            "Diabetes_binary": diabetes_binary,
        }
    )
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return str(out)
