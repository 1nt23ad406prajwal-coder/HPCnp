import json
import uuid
from pathlib import Path
from flask import Blueprint, current_app, g, jsonify, request
from backend.extensions import db
from backend.models import Dataset, DatasetConfiguration, DatasetFeature
from backend.services.auth_service import log_audit, roles_required, token_required
from ml.dataset_config import DatasetConfigStore
from ml.dataset_manager import is_allowed_csv, save_uploaded_csv
from ml.dataset_validator import inspect_csv_dataset, validate_feature_configuration

datasets_bp = Blueprint("datasets", __name__, url_prefix="/api")


def _upsert_validation_and_db(
    file_path: str,
    original_name: str,
    name: str,
    source: str,
    version: str,
    user_id: int | None,
    replace_dataset_id: int | None = None,
) -> tuple[Dataset, dict]:
    report = inspect_csv_dataset(file_path)

    if replace_dataset_id is not None:
        dataset = db.session.get(Dataset, replace_dataset_id)
        if not dataset:
            raise LookupError("Dataset to replace was not found.")
        dataset.name = name or dataset.name
        dataset.source = source or dataset.source
        dataset.version = version or dataset.version
        dataset.original_filename = original_name
        dataset.file_path = file_path
        dataset.file_size_bytes = report["file_size_bytes"]
        dataset.num_rows = report["num_rows"]
        dataset.num_columns = report["num_columns"]
        dataset.validation_report_json = json.dumps(report)
        # Mark older configurations non-current so user explicitly confirms new columns
        DatasetConfiguration.query.filter_by(dataset_id=dataset.id, is_current=True).update(
            {"is_current": False}
        )
    else:
        dataset_uid = f"DS-{uuid.uuid4().hex[:8].upper()}"
        has_any = Dataset.query.count() > 0
        dataset = Dataset(
            dataset_uid=dataset_uid,
            name=name or Path(original_name).stem,
            source=source or "Manual CSV Upload",
            version=version or "1.0",
            original_filename=original_name,
            file_path=file_path,
            file_size_bytes=report["file_size_bytes"],
            num_rows=report["num_rows"],
            num_columns=report["num_columns"],
            is_active=not has_any,
            uploaded_by_user_id=user_id,
            validation_report_json=json.dumps(report),
        )
        db.session.add(dataset)

    db.session.commit()

    store = DatasetConfigStore(current_app.config["DATASET_CONFIG_PATH"])
    store.upsert_dataset(
        dataset_uid=dataset.dataset_uid,
        dataset_name=dataset.name,
        file_path=dataset.file_path,
        extra={"source": dataset.source, "version": dataset.version},
    )
    if dataset.is_active:
        store.set_active(dataset.dataset_uid)

    return dataset, report


@datasets_bp.route("/datasets/upload", methods=["POST"])
@roles_required("administrator", "doctor", "laboratory_staff")
def upload_dataset():
    if "file" not in request.files:
        return jsonify({"error": "CSV file field 'file' is required."}), 400
    file_obj = request.files["file"]
    if not file_obj or not file_obj.filename:
        return jsonify({"error": "No file selected."}), 400
    if not is_allowed_csv(file_obj.filename):
        return jsonify({"error": "Only .csv files are accepted."}), 400

    name = (request.form.get("name") or Path(file_obj.filename).stem).strip()
    source = (request.form.get("source") or "Manual CSV Upload").strip()
    version = (request.form.get("version") or "1.0").strip()
    replace_id = request.form.get("replace_dataset_id", type=int)

    try:
        original_name, saved_path = save_uploaded_csv(file_obj, current_app.config["UPLOAD_FOLDER"])
        dataset, report = _upsert_validation_and_db(
            file_path=saved_path,
            original_name=original_name,
            name=name,
            source=source,
            version=version,
            user_id=g.current_user.id,
            replace_dataset_id=replace_id,
        )
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Failed to inspect uploaded CSV: {exc}"}), 400

    log_audit(
        "dataset_uploaded",
        "dataset",
        dataset.dataset_uid,
        details=f"Rows={dataset.num_rows}, Cols={dataset.num_columns}",
    )
    return jsonify({"dataset": dataset.to_dict(include_validation=True), "validation_report": report}), 201


@datasets_bp.route("/datasets", methods=["GET"])
@token_required
def list_datasets():
    datasets = Dataset.query.order_by(Dataset.uploaded_at.desc()).all()
    return jsonify({"datasets": [d.to_dict(include_validation=False) for d in datasets]}), 200


@datasets_bp.route("/datasets/<int:dataset_id>", methods=["GET"])
@token_required
def get_dataset(dataset_id: int):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found."}), 404
    return jsonify({"dataset": dataset.to_dict(include_validation=True)}), 200


@datasets_bp.route("/datasets/<int:dataset_id>/validate", methods=["POST"])
@roles_required("administrator", "doctor", "laboratory_staff")
def validate_dataset(dataset_id: int):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found."}), 404
    try:
        report = inspect_csv_dataset(dataset.file_path)
    except Exception as exc:
        return jsonify({"error": f"Dataset validation failed: {exc}"}), 400
    dataset.num_rows = report["num_rows"]
    dataset.num_columns = report["num_columns"]
    dataset.file_size_bytes = report["file_size_bytes"]
    dataset.validation_report_json = json.dumps(report)
    db.session.commit()
    log_audit("dataset_validated", "dataset", dataset.dataset_uid)
    return jsonify({"dataset": dataset.to_dict(include_validation=True), "validation_report": report}), 200


@datasets_bp.route("/datasets/<int:dataset_id>/configure", methods=["POST"])
@roles_required("administrator", "doctor", "laboratory_staff")
def configure_dataset(dataset_id: int):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found."}), 404

    data = request.get_json(silent=True) or {}
    target_column = (data.get("target_column") or "").strip()
    feature_columns = data.get("feature_columns") or []
    column_mappings = data.get("column_mappings") or {}
    activate = bool(data.get("activate", True))

    if not isinstance(feature_columns, list):
        return jsonify({"error": "feature_columns must be a list of column names."}), 400

    try:
        validated = validate_feature_configuration(dataset.file_path, target_column, feature_columns)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    DatasetConfiguration.query.filter_by(dataset_id=dataset.id, is_current=True).update(
        {"is_current": False}
    )

    cfg = DatasetConfiguration(
        dataset_id=dataset.id,
        target_column=target_column,
        positive_label=(data.get("positive_label") or "").strip() or None,
        problem_type=(data.get("problem_type") or "classification").strip(),
        is_current=True,
        config_json=json.dumps(
            {
                "classes": validated["classes"],
                "class_distribution": validated["class_distribution"],
                "column_mappings": column_mappings,
            }
        ),
        configured_by_user_id=g.current_user.id,
    )
    db.session.add(cfg)
    db.session.flush()

    for col in feature_columns:
        meta = validated["feature_metadata"].get(col, {})
        mapping = column_mappings.get(col, {}) if isinstance(column_mappings, dict) else {}
        feat = DatasetFeature(
            configuration_id=cfg.id,
            column_name=col,
            mapped_name=(mapping.get("mapped_name") if isinstance(mapping, dict) else None) or col,
            data_type=meta.get("data_type", "numerical"),
            is_selected=True,
            unit=mapping.get("unit") if isinstance(mapping, dict) else None,
            min_val=meta.get("min_val"),
            max_val=meta.get("max_val"),
            mean_val=meta.get("mean_val"),
            missing_count=meta.get("missing_count", 0),
        )
        db.session.add(feat)

    if activate:
        Dataset.query.update({"is_active": False})
        dataset.is_active = True

    db.session.commit()

    store = DatasetConfigStore(current_app.config["DATASET_CONFIG_PATH"])
    store.upsert_dataset(
        dataset_uid=dataset.dataset_uid,
        dataset_name=dataset.name,
        file_path=dataset.file_path,
        target_column=target_column,
        feature_columns=feature_columns,
        extra={"classes": validated["classes"], "column_mappings": column_mappings},
    )
    if dataset.is_active:
        store.set_active(dataset.dataset_uid)

    log_audit(
        "dataset_configured",
        "dataset",
        dataset.dataset_uid,
        details=f"Target={target_column}, Features={len(feature_columns)}",
    )
    return jsonify({"dataset": dataset.to_dict(include_validation=True), "configuration": cfg.to_dict()}), 200


@datasets_bp.route("/datasets/<int:dataset_id>/activate", methods=["POST"])
@roles_required("administrator", "doctor", "laboratory_staff")
def activate_dataset(dataset_id: int):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found."}), 404
    Dataset.query.update({"is_active": False})
    dataset.is_active = True
    db.session.commit()
    store = DatasetConfigStore(current_app.config["DATASET_CONFIG_PATH"])
    store.set_active(dataset.dataset_uid)
    log_audit("dataset_activated", "dataset", dataset.dataset_uid)
    return jsonify({"dataset": dataset.to_dict()}), 200


@datasets_bp.route("/datasets/<int:dataset_id>", methods=["DELETE"])
@roles_required("administrator")
def delete_dataset(dataset_id: int):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found."}), 404
    if dataset.models.count() > 0:
        return (
            jsonify(
                {
                    "error": "Cannot delete dataset with associated trained model versions. Keep historical versions or remove models first."
                }
            ),
            409,
        )
    uid = dataset.dataset_uid
    db.session.delete(dataset)
    db.session.commit()
    store = DatasetConfigStore(current_app.config["DATASET_CONFIG_PATH"])
    store.remove_dataset(uid)
    log_audit("dataset_deleted", "dataset", uid)
    return jsonify({"message": "Dataset deleted successfully."}), 200
