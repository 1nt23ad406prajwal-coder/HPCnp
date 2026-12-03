import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _resolve_mongo_uri() -> str:
    explicit = os.getenv("MONGODB_URI", "").strip()
    if explicit:
        return explicit
    db_url = os.getenv("DATABASE_URL", "").strip()
    if db_url.startswith("mongodb://") or db_url.startswith("mongodb+srv://"):
        return db_url
    return ""


def _resolve_database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url or url.startswith("mongodb://") or url.startswith("mongodb+srv://"):
        db_path = BASE_DIR / "backend" / "instance" / "hpc_diabetes.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{db_path.as_posix()}"
    if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
        rel = url[len("sqlite:///") :]
        # Avoid ambiguous relative instance paths across CLI vs module entrypoints
        if ":" not in rel and not rel.startswith("/"):
            db_path = BASE_DIR / "backend" / "instance" / Path(rel).name
            db_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{db_path.as_posix()}"
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-change-in-production")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=12)

    SQLALCHEMY_DATABASE_URI = _resolve_database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MONGODB_URI = _resolve_mongo_uri()
    MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "glucohpc")

    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH_MB", "50")) * 1024 * 1024

    BASE_DIR = BASE_DIR
    UPLOAD_FOLDER = str(BASE_DIR / os.getenv("UPLOAD_FOLDER", "dataset/uploads"))
    IMAGE_UPLOAD_FOLDER = str(BASE_DIR / os.getenv("IMAGE_UPLOAD_FOLDER", "dataset/uploads/images"))
    MODEL_STORAGE_DIR = str(BASE_DIR / os.getenv("MODEL_STORAGE_DIR", "ml/saved_models"))
    REPORT_STORAGE_DIR = str(BASE_DIR / os.getenv("REPORT_STORAGE_DIR", "reports/generated"))
    DATASET_CONFIG_PATH = str(BASE_DIR / "ml" / "dataset_configs.json")
    MODEL_REGISTRY_PATH = str(BASE_DIR / "ml" / "saved_models" / "registry.json")

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]
    HPC_DEFAULT_WORKERS = int(os.getenv("HPC_DEFAULT_WORKERS", str(os.cpu_count() or 4)))


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    MONGODB_URI = ""
