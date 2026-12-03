import json
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from flask import current_app, has_app_context
from pymongo import MongoClient

_MONGO_CLIENT: Optional[MongoClient] = None
_MONGO_URI_CACHED: str = ""
_MONGO_BACKOFF_UNTIL: float = 0.0


def get_mongo_db(force_check: bool = False):
    global _MONGO_CLIENT, _MONGO_URI_CACHED, _MONGO_BACKOFF_UNTIL
    if not has_app_context() or current_app.config.get("TESTING"):
        return None
    if not force_check and time.monotonic() < _MONGO_BACKOFF_UNTIL:
        return None
    uri = current_app.config.get("MONGODB_URI", "")
    if not uri:
        return None
    try:
        if _MONGO_CLIENT is None or _MONGO_URI_CACHED != uri:
            _MONGO_CLIENT = MongoClient(uri, serverSelectionTimeoutMS=2500)
            _MONGO_URI_CACHED = uri
        db_name = current_app.config.get("MONGODB_DB_NAME", "glucohpc")
        return _MONGO_CLIENT[db_name]
    except Exception:
        _MONGO_BACKOFF_UNTIL = time.monotonic() + 60.0
        return None


def ping_mongo() -> Dict[str, Any]:
    global _MONGO_BACKOFF_UNTIL
    try:
        mdb = get_mongo_db(force_check=True)
        if mdb is None:
            return {"configured": False, "connected": False}
        mdb.client.admin.command("ping")
        _MONGO_BACKOFF_UNTIL = 0.0
        return {"configured": True, "connected": True, "database": mdb.name}
    except Exception as exc:
        _MONGO_BACKOFF_UNTIL = time.monotonic() + 60.0
        return {"configured": True, "connected": False, "error": str(exc)}


def _serialize_model_columns(obj) -> Dict[str, Any]:
    """Serialize SQLAlchemy column attributes safely without issuing extra relationship queries."""
    doc: Dict[str, Any] = {}
    for col in obj.__table__.columns:
        name = col.name
        if name == "password_hash":
            continue
        val = getattr(obj, name, None)
        if isinstance(val, datetime):
            doc[name] = val.isoformat()
        elif name.endswith("_json") and isinstance(val, str):
            clean_key = name[:-5]
            try:
                doc[clean_key] = json.loads(val)
            except Exception:
                doc[name] = val
        else:
            doc[name] = val
    return doc


def sync_document_to_mongo(collection_name: str, key_field: str, doc: Dict[str, Any]) -> bool:
    """Mirror a serialized record into MongoDB Atlas safely without blocking SQL persistence."""
    global _MONGO_BACKOFF_UNTIL
    try:
        mdb = get_mongo_db()
        if mdb is None or key_field not in doc or doc[key_field] is None:
            return False
        payload = {**doc, "_synced_at": datetime.now(timezone.utc).isoformat()}
        mdb[collection_name].update_one(
            {key_field: doc[key_field]},
            {"$set": payload},
            upsert=True,
        )
        return True
    except Exception:
        _MONGO_BACKOFF_UNTIL = time.monotonic() + 60.0
        return False


def attach_mongo_sync_listeners(db_instance) -> None:
    """Attach SQLAlchemy commit listeners to mirror records to MongoDB Atlas when configured."""
    from sqlalchemy import event
    from backend.models import (
        AuditLog,
        Dataset,
        Doctor,
        HPCBenchmark,
        Hospital,
        LabReport,
        MLModel,
        Patient,
        Prediction,
        User,
    )

    model_map = {
        Hospital: ("hospitals", "hospital_code"),
        User: ("users", "username"),
        Doctor: ("doctors", "doctor_code"),
        Patient: ("patients", "patient_uid"),
        LabReport: ("lab_reports", "report_uid"),
        Dataset: ("datasets", "dataset_uid"),
        MLModel: ("models", "model_uid"),
        Prediction: ("predictions", "prediction_uid"),
        HPCBenchmark: ("hpc_benchmarks", "benchmark_uid"),
        AuditLog: ("audit_logs", "id"),
    }

    @event.listens_for(db_instance.session, "after_flush")
    def _collect_pending(session, _flush_context):
        if get_mongo_db() is None:
            return
        pending = session.info.setdefault("_mongo_pending", [])
        for obj in list(session.new) + list(session.dirty):
            spec = model_map.get(type(obj))
            if spec:
                doc = _serialize_model_columns(obj)
                pending.append((spec[0], spec[1], doc))

    @event.listens_for(db_instance.session, "after_commit")
    def _flush_to_mongo(session):
        pending = session.info.pop("_mongo_pending", [])
        if not pending or get_mongo_db() is None:
            return
        for coll, key_field, doc in pending:
            sync_document_to_mongo(coll, key_field, doc)

    @event.listens_for(db_instance.session, "after_rollback")
    def _clear_pending(session):
        session.info.pop("_mongo_pending", None)
