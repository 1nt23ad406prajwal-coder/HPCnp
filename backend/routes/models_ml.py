import json
from flask import Blueprint, current_app, g, jsonify, request
from backend.extensions import db
from backend.models import Dataset, MLModel, ModelMetric
from backend.services.auth_service import log_audit, roles_required, token_required
from ml.model_registry import ModelRegistryStore
from ml.train_model import SUPPORTED_ALGORITHMS, train_and_evaluate_models

models_bp = Blueprint("models_ml", __name__, url_prefix="/api")


@models_bp.route("/models/algorithms", methods=["GET"])
@token_required
def list_supported_algorithms():
    return (
        jsonify(
            {
                "algorithms": [
                    {"key": k, "name": v["display_name"]}
                    for k, v in SUPPORTED_ALGORITHMS.items()
                ]
            }
        ),
        200,
    )


@models_bp.route("/models/train", methods=["POST"])
@roles_required("administrator", "doctor", "laboratory_staff")
def train_models():
    data = request.get_json(silent=True) or {}
    dataset_id = data.get("dataset_id")
    if dataset_id:
        dataset = db.session.get(Dataset, int(dataset_id))
    else:
        dataset = Dataset.query.filter_by(is_active=True).first()
    if not dataset:
        return jsonify({"error": "No active or specified dataset found. Upload a dataset first."}), 404

    cfg = dataset.get_current_configuration()
    if not cfg:
        return (
            jsonify(
                {
                    "error": "Dataset must be configured (target and input features confirmed) before training."
                }
            ),
            400,
        )

    cfg_dict = cfg.to_dict()
    feature_columns = cfg_dict["feature_columns"]
    feature_metadata = {f["column_name"]: f for f in cfg_dict["features"] if f["is_selected"]}
    algorithms = data.get("algorithms")
    test_size = float(data.get("test_size", 0.2))
    calibrate = bool(data.get("calibrate", True))
    drop_duplicates = bool(data.get("drop_duplicates", False))
    auto_activate_best = bool(data.get("auto_activate_best", True))

    try:
        result = train_and_evaluate_models(
            dataset_id=dataset.id,
            dataset_version=dataset.version,
            file_path=dataset.file_path,
            target_column=cfg.target_column,
            feature_columns=feature_columns,
            feature_metadata=feature_metadata,
            model_storage_dir=current_app.config["MODEL_STORAGE_DIR"],
            algorithms=algorithms,
            test_size=test_size,
            calibrate=calibrate,
            drop_duplicates=drop_duplicates,
            positive_label=cfg.positive_label,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Model training failed: {exc}"}), 500

    registry = ModelRegistryStore(current_app.config["MODEL_REGISTRY_PATH"])
    best_uid = result["best_model_uid"]
    if auto_activate_best and best_uid:
        MLModel.query.update({"is_active": False})

    saved_models = []
    for m in result["models"]:
        is_best = auto_activate_best and (m["model_uid"] == best_uid)
        db_model = MLModel(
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
            trained_by_user_id=g.current_user.id,
        )
        db.session.add(db_model)
        db.session.flush()

        metrics_data = m["metrics"]
        db_metric = ModelMetric(
            model_id=db_model.id,
            accuracy=metrics_data["accuracy"],
            precision_score=metrics_data["precision"],
            recall_score=metrics_data["recall"],
            f1_score=metrics_data["f1_score"],
            roc_auc=metrics_data["roc_auc"],
            cv_mean_f1=metrics_data.get("cv_mean_f1"),
            cv_std_f1=metrics_data.get("cv_std_f1"),
            confusion_matrix_json=json.dumps(metrics_data["confusion_matrix"]),
            roc_curve_json=json.dumps(metrics_data.get("roc_curve", {})),
            classification_report_json=json.dumps(metrics_data.get("classification_report", {})),
            feature_importance_json=json.dumps(metrics_data.get("feature_importance", [])),
        )
        db.session.add(db_metric)
        registry.register_model(m, activate=is_best)
        saved_models.append(db_model)

    db.session.commit()
    log_audit(
        "models_trained",
        "model",
        best_uid,
        details=f"Dataset={dataset.dataset_uid}, Count={len(saved_models)}",
    )
    return (
        jsonify(
            {
                "message": f"Trained {len(saved_models)} model(s) successfully.",
                "best_model_uid": best_uid,
                "preprocessing_summary": result["preprocessing_summary"],
                "models": [m.to_dict(include_metrics=True) for m in saved_models],
            }
        ),
        201,
    )


@models_bp.route("/models", methods=["GET"])
@token_required
def list_models():
    dataset_id = request.args.get("dataset_id", type=int)
    query = MLModel.query
    if dataset_id is not None:
        query = query.filter_by(dataset_id=dataset_id)
    models = query.order_by(MLModel.trained_at.desc()).all()
    return jsonify({"models": [m.to_dict(include_metrics=True) for m in models]}), 200


@models_bp.route("/models/<int:model_id>", methods=["GET"])
@token_required
def get_model(model_id: int):
    model = db.session.get(MLModel, model_id)
    if not model:
        return jsonify({"error": "Model not found."}), 404
    return jsonify({"model": model.to_dict(include_metrics=True)}), 200


@models_bp.route("/models/<int:model_id>/activate", methods=["POST"])
@roles_required("administrator", "doctor", "laboratory_staff")
def activate_model(model_id: int):
    model = db.session.get(MLModel, model_id)
    if not model:
        return jsonify({"error": "Model not found."}), 404
    MLModel.query.update({"is_active": False})
    model.is_active = True
    db.session.commit()

    registry = ModelRegistryStore(current_app.config["MODEL_REGISTRY_PATH"])
    registry.set_active(model.model_uid)
    log_audit("model_activated", "model", model.model_uid, details=f"Version={model.version}")
    return jsonify({"model": model.to_dict(include_metrics=True)}), 200


@models_bp.route("/models/<int:model_id>/metrics", methods=["GET"])
@token_required
def get_model_metrics(model_id: int):
    model = db.session.get(MLModel, model_id)
    if not model:
        return jsonify({"error": "Model not found."}), 404
    if not model.metrics:
        return jsonify({"error": "Metrics not found for this model."}), 404
    return jsonify({"model_id": model.id, "model_uid": model.model_uid, "metrics": model.metrics.to_dict()}), 200


@models_bp.route("/models/<int:model_id>/features", methods=["GET"])
@token_required
def get_model_features(model_id: int):
    model = db.session.get(MLModel, model_id)
    if not model:
        return jsonify({"error": "Model not found."}), 404
    return (
        jsonify(
            {
                "model_id": model.id,
                "model_uid": model.model_uid,
                "model_name": model.name,
                "version": model.version,
                "target_column": model.target_column,
                "feature_columns": model.get_feature_columns(),
                "feature_metadata": model.get_feature_metadata(),
            }
        ),
        200,
    )
