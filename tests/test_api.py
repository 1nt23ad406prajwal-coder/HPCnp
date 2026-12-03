import io
from pathlib import Path
import pandas as pd
from tests.conftest import auth_header


def _login(client, username, password):
    resp = client.post("/api/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return resp.get_json()["token"]


def test_auth_rbac_patient_lab_dataset_ml_hpc_pdf_e2e(client, tmp_path):
    # 1. Registration & Login & RBAC
    reg_lab = client.post(
        "/api/register",
        json={
            "username": "lab_user1",
            "email": "lab1@test.edu",
            "full_name": "Lab User",
            "password": "Password123!",
            "role": "laboratory_staff",
        },
    )
    assert reg_lab.status_code == 201
    lab_token = reg_lab.get_json()["token"]

    # Unauthenticated request must return 401
    assert client.get("/api/patients").status_code == 401

    # Lab staff cannot access admin audit logs (403)
    assert client.get("/api/audit-logs", headers=auth_header(lab_token)).status_code == 403

    admin_token = _login(client, "test_admin", "Admin123!")
    assert client.get("/api/audit-logs", headers=auth_header(admin_token)).status_code == 200

    # 2. Patient Creation & Lab Report Creation
    pat_resp = client.post(
        "/api/patients",
        json={"full_name": "Synthetic Patient One", "age": 46, "gender": "Female"},
        headers=auth_header(lab_token),
    )
    assert pat_resp.status_code == 201
    patient = pat_resp.get_json()["patient"]
    assert patient["patient_uid"].startswith("PAT-")

    lab_resp = client.post(
        "/api/lab-reports",
        json={
            "patient_id": patient["id"],
            "test_name": "Glycemic Panel",
            "parameters": {"GlucoseLevel": 152.0, "HbA1cIndex": 7.2, "BodyMass": 31.4},
            "units": {"GlucoseLevel": "mg/dL", "HbA1cIndex": "%"},
        },
        headers=auth_header(lab_token),
    )
    assert lab_resp.status_code == 201

    # 3. Dataset Upload, Validation, Replacement & Feature Configuration
    df1 = pd.DataFrame(
        {
            "GlucoseLevel": [90, 160, 88, 175, 110, 190] * 12,
            "HbA1cIndex": [5.1, 7.6, 5.0, 8.2, 5.8, 8.9] * 12,
            "BodyMass": [22.5, 33.1, 21.8, 35.0, 26.2, 37.5] * 12,
            "OutcomeClass": [0, 1, 0, 1, 0, 1] * 12,
        }
    )
    csv_buf = io.BytesIO(df1.to_csv(index=False).encode("utf-8"))
    up_resp = client.post(
        "/api/datasets/upload",
        data={"file": (csv_buf, "custom_panel.csv"), "name": "Custom Panel", "version": "1.0"},
        content_type="multipart/form-data",
        headers=auth_header(admin_token),
    )
    assert up_resp.status_code == 201
    ds_id = up_resp.get_json()["dataset"]["id"]

    # Replace dataset with a different column structure and verify schema updates cleanly
    df2 = pd.DataFrame(
        {
            "GlucoseLevel": [92, 168, 85, 180, 105, 195] * 12,
            "HbA1cIndex": [5.2, 7.5, 4.9, 8.4, 5.7, 9.1] * 12,
            "BodyMass": [23.0, 32.8, 22.1, 34.4, 25.9, 36.2] * 12,
            "AgeYears": [29, 55, 25, 61, 38, 64] * 12,
            "DiabetesStatus": [0, 1, 0, 1, 0, 1] * 12,
        }
    )
    csv_buf2 = io.BytesIO(df2.to_csv(index=False).encode("utf-8"))
    rep_resp = client.post(
        "/api/datasets/upload",
        data={
            "file": (csv_buf2, "custom_panel_v2.csv"),
            "name": "Custom Panel V2",
            "version": "2.0",
            "replace_dataset_id": str(ds_id),
        },
        content_type="multipart/form-data",
        headers=auth_header(admin_token),
    )
    assert rep_resp.status_code == 201
    assert "AgeYears" in rep_resp.get_json()["validation_report"]["columns"]

    cfg_resp = client.post(
        f"/api/datasets/{ds_id}/configure",
        json={
            "target_column": "DiabetesStatus",
            "feature_columns": ["GlucoseLevel", "HbA1cIndex", "BodyMass", "AgeYears"],
            "activate": True,
        },
        headers=auth_header(admin_token),
    )
    assert cfg_resp.status_code == 200

    # 4. Model Training, Activation & Dynamic Prediction + SHAP
    train_resp = client.post(
        "/api/models/train",
        json={
            "dataset_id": ds_id,
            "algorithms": ["logistic_regression", "random_forest"],
            "auto_activate_best": True,
        },
        headers=auth_header(admin_token),
    )
    assert train_resp.status_code == 201
    trained_models = train_resp.get_json()["models"]
    assert len(trained_models) == 2
    model_id = trained_models[0]["id"]

    feat_resp = client.get(f"/api/models/{model_id}/features", headers=auth_header(lab_token))
    assert feat_resp.status_code == 200
    assert feat_resp.get_json()["feature_columns"] == [
        "GlucoseLevel",
        "HbA1cIndex",
        "BodyMass",
        "AgeYears",
    ]

    pred_resp = client.post(
        "/api/predict",
        json={
            "patient_id": patient["id"],
            "model_id": model_id,
            "input_parameters": {
                "GlucoseLevel": 165,
                "HbA1cIndex": 7.7,
                "BodyMass": 33.0,
                "AgeYears": 54,
            },
        },
        headers=auth_header(lab_token),
    )
    assert pred_resp.status_code == 201
    prediction = pred_resp.get_json()["prediction"]
    assert prediction["explanation"] is not None
    assert len(prediction["explanation"]["contributions"]) == 4

    # 5. PDF Generation
    pdf_resp = client.get(
        f"/api/reports/{prediction['id']}/pdf", headers=auth_header(lab_token)
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.mimetype == "application/pdf"
    assert pdf_resp.data[:4] == b"%PDF"

    # 6. HPC Endpoints
    seq_resp = client.post(
        "/api/hpc/sequential",
        json={"model_id": model_id, "record_count": 30},
        headers=auth_header(admin_token),
    )
    assert seq_resp.status_code == 200
    assert seq_resp.get_json()["processed_records"] == 30

    par_resp = client.post(
        "/api/hpc/parallel",
        json={"model_id": model_id, "record_count": 30, "worker_count": 2},
        headers=auth_header(admin_token),
    )
    assert par_resp.status_code == 200
    assert par_resp.get_json()["processed_records"] == 30

    bench_resp = client.post(
        "/api/hpc/benchmark",
        json={"model_id": model_id, "record_count": 30, "worker_count": 2},
        headers=auth_header(admin_token),
    )
    assert bench_resp.status_code == 201
    assert bench_resp.get_json()["results_match"] is True

    # 7. Strict per-user isolation: second non-admin user cannot view or access lab_user1's records
    reg_doc2 = client.post(
        "/api/register",
        json={
            "username": "doc_user2",
            "email": "doc2@test.edu",
            "full_name": "Doctor Two",
            "password": "Password123!",
            "role": "doctor",
        },
    )
    assert reg_doc2.status_code == 201
    doc2_token = reg_doc2.get_json()["token"]

    assert client.get("/api/patients", headers=auth_header(doc2_token)).get_json()["patients"] == []
    assert client.get(f"/api/patients/{patient['id']}", headers=auth_header(doc2_token)).status_code == 403
    assert client.get("/api/lab-reports", headers=auth_header(doc2_token)).get_json()["lab_reports"] == []
    assert client.get("/api/predictions", headers=auth_header(doc2_token)).get_json()["predictions"] == []
    assert client.get(f"/api/reports/{prediction['id']}/pdf", headers=auth_header(doc2_token)).status_code == 403
    assert client.get("/api/hpc/benchmark", headers=auth_header(doc2_token)).get_json()["benchmarks"] == []


def test_gitignore_protects_sensitive_files():
    gitignore = Path(".gitignore").read_text(encoding="utf-8")
    for pattern in (".env", "kaggle.json", "*.db", "dataset/uploads/", "reports/generated/", "venv/"):
        assert pattern in gitignore
