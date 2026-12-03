from pathlib import Path
from datetime import datetime, timezone
import json
import uuid
from backend.extensions import db
from backend.models import (
    Dataset,
    DatasetConfiguration,
    DatasetFeature,
    Doctor,
    Hospital,
    LabReport,
    MLModel,
    ModelMetric,
    Patient,
    User,
)
from ml.dataset_config import DatasetConfigStore
from ml.dataset_manager import copy_local_csv, generate_synthetic_diabetes_csv
from ml.dataset_validator import inspect_csv_dataset, validate_feature_configuration
from ml.model_registry import ModelRegistryStore
from ml.train_model import train_and_evaluate_models


def seed_database(train_initial_models: bool = True, existing_app=None) -> None:
    if existing_app is not None:
        app = existing_app
    else:
        from backend.app import create_app

        app = create_app()
    with app.app_context():
        db.create_all()

        # 1. Default Hospital
        hospital = Hospital.query.filter_by(hospital_code="HOSP-DEMO-01").first()
        if not hospital:
            hospital = Hospital(
                hospital_code="HOSP-DEMO-01",
                name="GlucoHPC Teaching & Research Medical Center (Demo)",
                contact_email="contact@glucohpc-demo.edu",
                contact_phone="+1-555-0192",
                address="100 Academic Health Blvd, Simulation Campus",
            )
            db.session.add(hospital)
            db.session.flush()

        # 2. Default Accounts (User and Doctor Roles)
        demo_users = [
            ("dr_sharma", "dr.sharma@glucohpc-demo.edu", "DoctorPass123!", "Dr. Aarav Sharma", "doctor"),
            ("user_demo", "user@glucohpc-demo.edu", "UserPass123!", "Priya Nair (User)", "user"),
        ]
        created_users = {}
        for uname, email, pwd, full_name, role in demo_users:
            u = User.query.filter_by(username=uname).first()
            if not u:
                u = User(
                    username=uname,
                    email=email,
                    full_name=full_name,
                    role=role,
                    hospital_id=hospital.id,
                    is_active=True,
                )
                u.set_password(pwd)
                db.session.add(u)
                db.session.flush()
            created_users[uname] = u

        doctor = Doctor.query.filter_by(doctor_code="DOC-0001").first()
        if not doctor:
            doctor = Doctor(
                user_id=created_users["dr_sharma"].id,
                hospital_id=hospital.id,
                doctor_code="DOC-0001",
                full_name="Dr. Aarav Sharma",
                department="Endocrinology & Metabolic Research",
                specialization="Diabetology",
                license_number="DEMO-LIC-2026",
                contact_phone="+1-555-0144",
            )
            db.session.add(doctor)
            db.session.flush()

        # 3. Synthetic Demonstration Patients & Lab Reports
        if Patient.query.count() == 0:
            synthetic_patients = [
                {
                    "patient_uid": "PAT-DEMO-001",
                    "full_name": "Demo Patient A (Synthetic)",
                    "age": 48,
                    "gender": "Female",
                    "medical_history": "Synthetic educational profile: family history of type 2 diabetes.",
                    "lab": {
                        "Age": 48,
                        "FastingGlucose_mg_dL": 146.0,
                        "HbA1c_pct": 7.1,
                        "BMI_kg_m2": 32.4,
                        "SystolicBP_mmHg": 136,
                        "Insulin_uIU_mL": 165.0,
                    },
                },
                {
                    "patient_uid": "PAT-DEMO-002",
                    "full_name": "Demo Patient B (Synthetic)",
                    "age": 31,
                    "gender": "Male",
                    "medical_history": "Synthetic educational profile: routine metabolic wellness check.",
                    "lab": {
                        "Age": 31,
                        "FastingGlucose_mg_dL": 89.0,
                        "HbA1c_pct": 5.1,
                        "BMI_kg_m2": 23.2,
                        "SystolicBP_mmHg": 114,
                        "Insulin_uIU_mL": 72.0,
                    },
                },
                {
                    "patient_uid": "PAT-DEMO-003",
                    "full_name": "Demo Patient C (Synthetic)",
                    "age": 57,
                    "gender": "Male",
                    "medical_history": "Synthetic educational profile: elevated BMI and borderline fasting glucose.",
                    "lab": {
                        "Age": 57,
                        "FastingGlucose_mg_dL": 118.0,
                        "HbA1c_pct": 6.1,
                        "BMI_kg_m2": 29.8,
                        "SystolicBP_mmHg": 132,
                        "Insulin_uIU_mL": 128.0,
                    },
                },
            ]
            for idx, sp in enumerate(synthetic_patients):
                is_user_owned = idx == 2
                creator_id = (
                    created_users["user_demo"].id if is_user_owned else created_users["dr_sharma"].id
                )
                p = Patient(
                    patient_uid=sp["patient_uid"],
                    hospital_id=hospital.id,
                    assigned_doctor_id=None if is_user_owned else doctor.id,
                    created_by_user_id=creator_id,
                    full_name=sp["full_name"],
                    age=sp["age"],
                    gender=sp["gender"],
                    medical_history=sp["medical_history"],
                    is_synthetic=True,
                )
                db.session.add(p)
                db.session.flush()
                lr = LabReport(
                    report_uid=f"LAB-{uuid.uuid4().hex[:8].upper()}",
                    patient_id=p.id,
                    entered_by_user_id=creator_id,
                    test_date=datetime.now(timezone.utc),
                    test_name="Fasting Metabolic & Glycemic Panel (Synthetic)",
                    parameters_json=json.dumps(sp["lab"]),
                    units_json=json.dumps(
                        {
                            "Age": "years",
                            "FastingGlucose_mg_dL": "mg/dL",
                            "HbA1c_pct": "%",
                            "BMI_kg_m2": "kg/m2",
                            "SystolicBP_mmHg": "mmHg",
                            "Insulin_uIU_mL": "uIU/mL",
                        }
                    ),
                    reference_ranges_json=json.dumps(
                        {
                            "FastingGlucose_mg_dL": "70 - 99 mg/dL",
                            "HbA1c_pct": "4.0 - 5.6 %",
                            "BMI_kg_m2": "18.5 - 24.9 kg/m2",
                            "SystolicBP_mmHg": "< 120 mmHg",
                        }
                    ),
                    notes="Synthetic educational record for system demonstration.",
                )
                db.session.add(lr)

        # 4. Synthetic Educational Dataset + Configuration
        base_dir = Path(app.config["BASE_DIR"])
        sample_csv = base_dir / "dataset" / "sample_synthetic_diabetes.csv"
        if not sample_csv.exists():
            generate_synthetic_diabetes_csv(sample_csv, n_samples=800, seed=42)

        dataset = Dataset.query.first()
        if not dataset:
            orig_name, uploaded_copy = copy_local_csv(sample_csv, app.config["UPLOAD_FOLDER"])
            report = inspect_csv_dataset(uploaded_copy)
            dataset = Dataset(
                dataset_uid="DS-SYNTH-001",
                name="Synthetic Educational Diabetes Dataset",
                source="Synthetic Programmatic Generator (Educational Demo)",
                version="1.0",
                original_filename=orig_name,
                file_path=uploaded_copy,
                file_size_bytes=report["file_size_bytes"],
                num_rows=report["num_rows"],
                num_columns=report["num_columns"],
                is_active=True,
                uploaded_by_user_id=created_users["dr_sharma"].id,
                validation_report_json=json.dumps(report),
            )
            db.session.add(dataset)
            db.session.flush()

            target_col = "DiabetesRiskOutcome"
            feature_cols = [
                "Age",
                "FastingGlucose_mg_dL",
                "HbA1c_pct",
                "BMI_kg_m2",
                "SystolicBP_mmHg",
                "Insulin_uIU_mL",
            ]
            validated = validate_feature_configuration(uploaded_copy, target_col, feature_cols)
            cfg = DatasetConfiguration(
                dataset_id=dataset.id,
                target_column=target_col,
                positive_label="1",
                problem_type="classification",
                is_current=True,
                config_json=json.dumps(
                    {
                        "classes": validated["classes"],
                        "class_distribution": validated["class_distribution"],
                    }
                ),
                configured_by_user_id=created_users["dr_sharma"].id,
            )
            db.session.add(cfg)
            db.session.flush()
            for col in feature_cols:
                meta = validated["feature_metadata"][col]
                db.session.add(
                    DatasetFeature(
                        configuration_id=cfg.id,
                        column_name=col,
                        mapped_name=col,
                        data_type=meta["data_type"],
                        is_selected=True,
                        min_val=meta.get("min_val"),
                        max_val=meta.get("max_val"),
                        mean_val=meta.get("mean_val"),
                        missing_count=meta.get("missing_count", 0),
                    )
                )

            store = DatasetConfigStore(app.config["DATASET_CONFIG_PATH"])
            store.upsert_dataset(
                dataset_uid=dataset.dataset_uid,
                dataset_name=dataset.name,
                file_path=dataset.file_path,
                target_column=target_col,
                feature_columns=feature_cols,
            )
            store.set_active(dataset.dataset_uid)

        db.session.commit()

        # 5. Train Initial 6 Models if none exist yet
        if train_initial_models and MLModel.query.count() == 0:
            cfg = dataset.get_current_configuration()
            cfg_dict = cfg.to_dict()
            feature_meta = {f["column_name"]: f for f in cfg_dict["features"]}
            res = train_and_evaluate_models(
                dataset_id=dataset.id,
                dataset_version=dataset.version,
                file_path=dataset.file_path,
                target_column=cfg.target_column,
                feature_columns=cfg_dict["feature_columns"],
                feature_metadata=feature_meta,
                model_storage_dir=app.config["MODEL_STORAGE_DIR"],
            )
            registry = ModelRegistryStore(app.config["MODEL_REGISTRY_PATH"])
            best_uid = res["best_model_uid"]
            for m in res["models"]:
                is_best = m["model_uid"] == best_uid
                db_m = MLModel(
                    model_uid=m["model_uid"],
                    name=m["name"],
                    algorithm=m["algorithm"],
                    version=m["version"],
                    dataset_id=dataset.id,
                    dataset_version=m["dataset_version"],
                    target_column=m["target_column"],
                    feature_columns_json=json.dumps(m["feature_columns"]),
                    feature_metadata_json=json.dumps(m["feature_metadata"]),
                    preprocessing_version=m["preprocessing_version"],
                    training_config_json=json.dumps(m["training_config"]),
                    artifact_path=m["artifact_path"],
                    is_active=is_best,
                    is_calibrated=m["is_calibrated"],
                    trained_by_user_id=created_users["dr_sharma"].id,
                )
                db.session.add(db_m)
                db.session.flush()
                md = m["metrics"]
                db.session.add(
                    ModelMetric(
                        model_id=db_m.id,
                        accuracy=md["accuracy"],
                        precision_score=md["precision"],
                        recall_score=md["recall"],
                        f1_score=md["f1_score"],
                        roc_auc=md["roc_auc"],
                        cv_mean_f1=md.get("cv_mean_f1"),
                        cv_std_f1=md.get("cv_std_f1"),
                        confusion_matrix_json=json.dumps(md["confusion_matrix"]),
                        roc_curve_json=json.dumps(md.get("roc_curve", {})),
                        classification_report_json=json.dumps(md.get("classification_report", {})),
                        feature_importance_json=json.dumps(md.get("feature_importance", [])),
                    )
                )
                registry.register_model(m, activate=is_best)
            db.session.commit()
            print(f"Seeded database and trained {len(res['models'])} initial models. Best: {best_uid}")
        else:
            print("Database already seeded.")


if __name__ == "__main__":
    seed_database(train_initial_models=True)
