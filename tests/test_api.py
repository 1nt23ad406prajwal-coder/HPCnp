import io
from pathlib import Path
import pandas as pd
from tests.conftest import auth_header


def _login(client, username, password):
    resp = client.post("/api/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return resp.get_json()["token"]


def test_auth_rbac_patient_lab_dataset_ml_hpc_pdf_e2e(client, tmp_path):
    # 1. Registration & Login & RBAC (Only 'user' and 'doctor' roles)
    reg_user = client.post(
        "/api/register",
        json={
            "username": "user_one",
            "email": "user1@test.edu",
            "full_name": "User One",
            "password": "Password123!",
            "role": "user",
        },
    )
    assert reg_user.status_code == 201
    user_token = reg_user.get_json()["token"]

    # Invalid role must be rejected
    bad_role = client.post(
        "/api/register",
        json={
            "username": "bad_role",
            "email": "bad@test.edu",
            "full_name": "Bad Role",
            "password": "Password123!",
            "role": "administrator",
        },
    )
    assert bad_role.status_code == 400

    # Unauthenticated request must return 401
    assert client.get("/api/patients").status_code == 401

    # Regular 'user' cannot access doctor-only management routes (403)
    assert client.get("/api/audit-logs", headers=auth_header(user_token)).status_code == 403
    assert client.post("/api/models/train", json={}, headers=auth_header(user_token)).status_code == 403

    # Role-portal login enforcement: doctor cannot log into 'user' portal
    wrong_portal = client.post(
        "/api/login",
        json={"username": "test_doctor", "password": "Doctor123!", "expected_role": "user"},
    )
    assert wrong_portal.status_code == 403

    doctor_token = _login(client, "test_doctor", "Doctor123!")
    assert client.get("/api/audit-logs", headers=auth_header(doctor_token)).status_code == 200

    # 2. User auto-profile + Patient Creation & Lab Report Creation
    initial_patients = client.get("/api/patients", headers=auth_header(user_token)).get_json()["patients"]
    assert len(initial_patients) == 1  # Auto-created self patient profile on 'user' registration

    pat_resp = client.post(
        "/api/patients",
        json={"full_name": "Synthetic Profile One", "age": 46, "gender": "Female"},
        headers=auth_header(user_token),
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
        headers=auth_header(user_token),
    )
    assert lab_resp.status_code == 201

    # 3. Dataset Upload, Validation, Replacement & Feature Configuration (Doctor role)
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
        headers=auth_header(doctor_token),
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
        headers=auth_header(doctor_token),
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
        headers=auth_header(doctor_token),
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
        headers=auth_header(doctor_token),
    )
    assert train_resp.status_code == 201
    trained_models = train_resp.get_json()["models"]
    assert len(trained_models) == 2
    model_id = trained_models[0]["id"]

    feat_resp = client.get(f"/api/models/{model_id}/features", headers=auth_header(user_token))
    assert feat_resp.status_code == 200
    assert feat_resp.get_json()["feature_columns"] == [
        "GlucoseLevel",
        "HbA1cIndex",
        "BodyMass",
        "AgeYears",
    ]

    # 4b. Image Upload for user input
    from PIL import Image

    img_buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(20, 90, 200)).save(img_buf, format="PNG")
    img_buf.seek(0)
    img_resp = client.post(
        "/api/uploads/image",
        data={"image": (img_buf, "lab_scan.png")},
        content_type="multipart/form-data",
        headers=auth_header(user_token),
    )
    assert img_resp.status_code == 201
    uploaded_img = img_resp.get_json()["image_filename"]
    assert client.get(f"/api/uploads/images/{uploaded_img}", headers=auth_header(user_token)).status_code == 200

    pred_resp = client.post(
        "/api/predict",
        json={
            "patient_id": patient["id"],
            "model_id": model_id,
            "image_filename": uploaded_img,
            "input_parameters": {
                "GlucoseLevel": 165,
                "HbA1cIndex": 7.7,
                "BodyMass": 33.0,
                "AgeYears": 54,
            },
        },
        headers=auth_header(user_token),
    )
    assert pred_resp.status_code == 201
    prediction = pred_resp.get_json()["prediction"]
    assert prediction["explanation"] is not None
    assert len(prediction["explanation"]["contributions"]) == 4
    assert prediction["image_filename"] == uploaded_img
    assert len(prediction["suggestions"]) >= 2
    # High glucose/HbA1c case automatically escalates to Doctor for consultation
    assert prediction["escalation_status"] == "pending_doctor_review"
    assert prediction["escalated_doctor_name"] == "Test Doctor"

    # Doctor sees the escalated case and sends consultation notes
    cons_resp = client.get("/api/consultations", headers=auth_header(doctor_token))
    assert cons_resp.status_code == 200
    assert any(c["id"] == prediction["id"] for c in cons_resp.get_json()["consultations"])

    rev_resp = client.post(
        f"/api/predictions/{prediction['id']}/review",
        json={"doctor_notes": "Please complete a confirmatory fasting HbA1c lab panel."},
        headers=auth_header(doctor_token),
    )
    assert rev_resp.status_code == 200
    assert rev_resp.get_json()["prediction"]["escalation_status"] == "reviewed"

    # 5. PDF Generation
    pdf_resp = client.get(
        f"/api/reports/{prediction['id']}/pdf", headers=auth_header(user_token)
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.mimetype == "application/pdf"
    assert pdf_resp.data[:4] == b"%PDF"

    # 6. HPC Endpoints (Doctor role)
    seq_resp = client.post(
        "/api/hpc/sequential",
        json={"model_id": model_id, "record_count": 30},
        headers=auth_header(doctor_token),
    )
    assert seq_resp.status_code == 200
    assert seq_resp.get_json()["processed_records"] == 30

    par_resp = client.post(
        "/api/hpc/parallel",
        json={"model_id": model_id, "record_count": 30, "worker_count": 2},
        headers=auth_header(doctor_token),
    )
    assert par_resp.status_code == 200
    assert par_resp.get_json()["processed_records"] == 30

    bench_resp = client.post(
        "/api/hpc/benchmark",
        json={"model_id": model_id, "record_count": 30, "worker_count": 2},
        headers=auth_header(doctor_token),
    )
    assert bench_resp.status_code == 201
    assert bench_resp.get_json()["results_match"] is True

    # 7. Strict per-user isolation: second user & doctor cannot view user_one's private records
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
    assert client.get(f"/api/uploads/images/{uploaded_img}", headers=auth_header(doc2_token)).status_code == 403
    assert client.get("/api/hpc/benchmark", headers=auth_header(doc2_token)).get_json()["benchmarks"] == []


def test_gitignore_protects_sensitive_files():
    gitignore = Path(".gitignore").read_text(encoding="utf-8")
    for pattern in (".env", "kaggle.json", "*.db", "dataset/uploads/", "reports/generated/", "venv/"):
        assert pattern in gitignore
