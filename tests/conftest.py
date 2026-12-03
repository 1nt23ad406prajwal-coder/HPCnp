import shutil
from pathlib import Path
import pytest
from backend.app import create_app
from backend.config import Config
from backend.extensions import db
from backend.models import Doctor, Hospital, User


@pytest.fixture()
def app(tmp_path):
    class PytestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        IMAGE_UPLOAD_FOLDER = str(tmp_path / "images")
        MODEL_STORAGE_DIR = str(tmp_path / "saved_models")
        REPORT_STORAGE_DIR = str(tmp_path / "reports")
        DATASET_CONFIG_PATH = str(tmp_path / "dataset_configs.json")
        MODEL_REGISTRY_PATH = str(tmp_path / "saved_models" / "registry.json")

    flask_app = create_app(PytestConfig)
    with flask_app.app_context():
        db.create_all()
        hosp = Hospital(hospital_code="HOSP-TEST", name="Test General Hospital")
        db.session.add(hosp)
        db.session.flush()

        doc = User(
            username="test_doctor",
            email="doctor@test.edu",
            full_name="Test Doctor",
            role="doctor",
            hospital_id=hosp.id,
        )
        doc.set_password("Doctor123!")
        db.session.add(doc)
        db.session.flush()
        db.session.add(
            Doctor(
                user_id=doc.id,
                hospital_id=hosp.id,
                doctor_code="DOC-TEST-01",
                full_name="Test Doctor",
                department="Endocrinology",
            )
        )
        db.session.commit()

    yield flask_app

    shutil.rmtree(tmp_path, ignore_errors=True)


@pytest.fixture()
def client(app):
    return app.test_client()


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
