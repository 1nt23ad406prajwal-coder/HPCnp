from collections import Counter
from flask import Blueprint, g, jsonify, request
from backend.extensions import db
from backend.models import Dataset, HPCBenchmark, LabReport, MLModel, Patient, Prediction
from backend.routes.patients import can_access_patient
from backend.services.auth_service import token_required

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api")


def _authorized_patients_and_predictions(user):
    patients = Patient.query.order_by(Patient.created_at.desc()).all()
    if user.role != "administrator":
        patients = [p for p in patients if can_access_patient(user, p)]
    allowed_patient_ids = {p.id for p in patients}

    reports = LabReport.query.order_by(LabReport.created_at.desc()).all()
    if user.role != "administrator":
        reports = [r for r in reports if r.patient_id in allowed_patient_ids]

    preds = Prediction.query.order_by(Prediction.created_at.desc()).all()
    if user.role != "administrator":
        preds = [p for p in preds if p.patient_id in allowed_patient_ids]

    return patients, reports, preds


@analytics_bp.route("/dashboard", methods=["GET"])
@token_required
def get_dashboard():
    patients, reports, preds = _authorized_patients_and_predictions(g.current_user)
    risk_counts = Counter(p.risk_category for p in preds)
    active_model = MLModel.query.filter_by(is_active=True).first()
    active_dataset = Dataset.query.filter_by(is_active=True).first()
    hpc_query = HPCBenchmark.query
    if g.current_user.role != "administrator":
        hpc_query = hpc_query.filter_by(run_by_user_id=g.current_user.id)
    latest_hpc = hpc_query.order_by(HPCBenchmark.created_at.desc()).first()
    all_models = MLModel.query.order_by(MLModel.trained_at.desc()).all()

    return (
        jsonify(
            {
                "totals": {
                    "patients": len(patients),
                    "lab_reports": len(reports),
                    "predictions": len(preds),
                    "datasets": Dataset.query.count(),
                    "models": len(all_models),
                },
                "risk_distribution": [
                    {"category": k, "count": v} for k, v in risk_counts.items()
                ],
                "active_dataset": active_dataset.to_dict() if active_dataset else None,
                "active_model": active_model.to_dict(include_metrics=True) if active_model else None,
                "latest_hpc_benchmark": latest_hpc.to_dict() if latest_hpc else None,
                "recent_patients": [p.to_dict() for p in patients[:5]],
                "recent_predictions": [p.to_dict() for p in preds[:6]],
                "model_performance_summary": [
                    {
                        "id": m.id,
                        "model_uid": m.model_uid,
                        "name": m.name,
                        "version": m.version,
                        "is_active": m.is_active,
                        "accuracy": m.metrics.accuracy if m.metrics else None,
                        "precision": m.metrics.precision_score if m.metrics else None,
                        "recall": m.metrics.recall_score if m.metrics else None,
                        "f1_score": m.metrics.f1_score if m.metrics else None,
                        "roc_auc": m.metrics.roc_auc if m.metrics else None,
                    }
                    for m in all_models[:10]
                    if m.metrics
                ],
            }
        ),
        200,
    )


@analytics_bp.route("/analytics", methods=["GET"])
@token_required
def get_analytics():
    patients, reports, preds = _authorized_patients_and_predictions(g.current_user)
    active_dataset = Dataset.query.filter_by(is_active=True).first()
    active_model = MLModel.query.filter_by(is_active=True).first()
    models = MLModel.query.order_by(MLModel.trained_at.desc()).all()

    risk_dist = Counter(p.risk_category for p in preds)
    class_dist = Counter(p.predicted_class for p in preds)

    return (
        jsonify(
            {
                "dataset_statistics": active_dataset.to_dict(include_validation=True)
                if active_dataset
                else None,
                "active_model": active_model.to_dict(include_metrics=True) if active_model else None,
                "models": [m.to_dict(include_metrics=True) for m in models],
                "prediction_distribution": {
                    "by_risk_category": [{"label": k, "count": v} for k, v in risk_dist.items()],
                    "by_predicted_class": [{"label": k, "count": v} for k, v in class_dist.items()],
                },
                "totals": {
                    "patients": len(patients),
                    "lab_reports": len(reports),
                    "predictions": len(preds),
                },
            }
        ),
        200,
    )


@analytics_bp.route("/model-metrics", methods=["GET"])
@token_required
def get_all_model_metrics():
    dataset_id = request.args.get("dataset_id", type=int)
    query = MLModel.query
    if dataset_id:
        query = query.filter_by(dataset_id=dataset_id)
    models = query.order_by(MLModel.trained_at.desc()).all()
    return (
        jsonify(
            {
                "models": [
                    {
                        "id": m.id,
                        "model_uid": m.model_uid,
                        "name": m.name,
                        "algorithm": m.algorithm,
                        "version": m.version,
                        "dataset_id": m.dataset_id,
                        "dataset_name": m.dataset.name if m.dataset else None,
                        "is_active": m.is_active,
                        "metrics": m.metrics.to_dict() if m.metrics else None,
                    }
                    for m in models
                ]
            }
        ),
        200,
    )


@analytics_bp.route("/feature-importance", methods=["GET"])
@token_required
def get_feature_importance():
    model_id = request.args.get("model_id", type=int)
    if model_id:
        model = db.session.get(MLModel, model_id)
    else:
        model = MLModel.query.filter_by(is_active=True).first()
    if not model or not model.metrics:
        return jsonify({"feature_importance": [], "model": None}), 200
    return (
        jsonify(
            {
                "model": {
                    "id": model.id,
                    "model_uid": model.model_uid,
                    "name": model.name,
                    "version": model.version,
                },
                "feature_importance": model.metrics.to_dict().get("feature_importance", []),
            }
        ),
        200,
    )
