# Dataset Sources & Management Guide

This project uses a **Dynamic Dataset Management System** — no dataset schema or file path is hardcoded into the ML pipeline or frontend forms.

## Supported Public Dataset Starting Points

You may manually download any compatible CSV dataset from authorized public sources and upload it via the **Datasets** page in the dashboard (or `POST /api/datasets/upload`):

1. **Pima Indians Diabetes Dataset (Kaggle / UCI)**
   - URL: https://www.kaggle.com/datasets/uciml/pima-indians-diabetes-database
   - Typical target: `Outcome` (binary diabetes classification)
   - Typical features: `Pregnancies`, `Glucose`, `BloodPressure`, `SkinThickness`, `Insulin`, `BMI`, `DiabetesPedigreeFunction`, `Age`

2. **Diabetes Health Indicators Dataset (CDC BRFSS / Kaggle)**
   - URL: https://www.kaggle.com/datasets/alexteboul/diabetes-health-indicators-dataset
   - Typical target: `Diabetes_binary` or `Diabetes_012`

3. **UCI Diabetes 130-US Hospitals Dataset (1999–2008)**
   - URL: https://archive.ics.uci.edu/dataset/296/diabetes+130+us+hospitals+for+years+1999+2008
   - **Important:** This dataset targets hospital encounters and readmission (`readmitted`), NOT blood-test diabetes diagnosis. Do not treat it as interchangeable with Pima or blood-test datasets.

## Synthetic Demonstration Dataset

`dataset/sample_synthetic_diabetes.csv` is a **100% synthetic** educational demonstration dataset generated programmatically (using realistic statistical distributions, NOT real patient data) so the application can be initialized, trained, and tested locally without requiring Kaggle API credentials.

## Privacy & Licensing Rules

- Never commit real patient records or private hospital CSVs to Git.
- Always inspect and confirm target and feature column mappings after uploading a CSV.
- Uploaded CSV files are stored in `dataset/uploads/` (excluded via `.gitignore`).
