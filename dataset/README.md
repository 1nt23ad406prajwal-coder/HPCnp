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

## Included Benchmark-Schema Datasets

Three distinct, privacy-safe synthetic datasets matching common clinical schemas are included and pre-registered so you can test multi-dataset switching, schema validation, and dynamic prediction forms immediately without external API credentials:

1. `dataset/sample_synthetic_diabetes.csv` (`800` rows, `7` columns): Metabolic blood-test panel (`Age`, `FastingGlucose_mg_dL`, `HbA1c_pct`, `BMI_kg_m2`, `SystolicBP_mmHg`, `Insulin_uIU_mL` -> `DiabetesRiskOutcome`).
2. `dataset/pima_compatible_diabetes.csv` (`768` rows, `9` columns): Classic Pima 8-feature screening schema (`Pregnancies`, `Glucose`, `BloodPressure`, `SkinThickness`, `Insulin`, `BMI`, `DiabetesPedigreeFunction`, `Age` -> `Outcome`).
3. `dataset/lifestyle_health_indicators.csv` (`1,000` rows, `9` columns): Mixed numerical + categorical CDC-style lifestyle schema (`FastingGlucose`, `BMI`, `HighBP`, `HighChol`, `PhysActivity`, `Smoker`, `AgeGroup`, `GenHlth_Score` -> `Diabetes_binary`).

## Privacy & Licensing Rules

- Never commit real patient records or private hospital CSVs to Git.
- Always inspect and confirm target and feature column mappings after uploading a CSV.
- Uploaded CSV files are stored in `dataset/uploads/` (excluded via `.gitignore`).
