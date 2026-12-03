import json
import uuid
from flask import Blueprint, g, jsonify, request
from backend.extensions import db
from backend.models import LabReport, MLModel, Patient, Prediction
from backend.routes.patients import can_access_patient
from backend.services.auth_service import log_audit, roles_required, token_required
from ml.predict import predict_single

predictions_bp = Blueprint("predictions", __name__, url_prefix="/api")


@predictions_bp.route("/predict", methods=["POST"])
@roles_required("user", "doctor")
def run_prediction():
    data = request.get_json(silent=True) or {}
    patient_id = data.get("patient_id")
    if not patient_id:
        return jsonify({"error": "patient_id is required."}), 400
    patient = db.session.get(Patient, int(patient_id))
    if not patient:
        return jsonify({"error": "Patient not found."}), 404
    if not can_access_patient(g.current_user, patient):
        return jsonify({"error": "Forbidden: unauthorized access to patient record."}), 403

    model_id = data.get("model_id")
    if model_id:
        model = db.session.get(MLModel, int(model_id))
    else:
        model = MLModel.query.filter_by(is_active=True).first()
    if not model:
        return jsonify({"error": "No active or specified trained model found."}), 404

    lab_report_id = data.get("lab_report_id")
    lab_report = None
    input_parameters = dict(data.get("input_parameters") or {})
    if lab_report_id:
        lab_report = db.session.get(LabReport, int(lab_report_id))
        if not lab_report or lab_report.patient_id != patient.id:
            return jsonify({"error": "Lab report not found for this patient."}), 404
        # Merge lab report parameters with explicit overrides (without inventing missing fields)
        merged = dict(lab_report.get_parameters())
        merged.update({k: v for k, v in input_parameters.items() if v is not None and v != ""})
        input_parameters = merged

    try:
        result = predict_single(
            artifact_path=model.artifact_path,
            input_parameters=input_parameters,
            include_explanation=True,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Prediction failed: {exc}"}), 500

    explanation = result.get("explanation")
    suggestions = result.get("suggestions") or []
    image_filename = (data.get("image_filename") or "").strip() or (
        lab_report.image_filename if lab_report else None
    )
    prediction = Prediction(
        prediction_uid=f"PRED-{uuid.uuid4().hex[:8].upper()}",
        patient_id=patient.id,
        lab_report_id=lab_report.id if lab_report else None,
        model_id=model.id,
        model_version=model.version,
        requested_by_user_id=g.current_user.id,
        input_parameters_json=json.dumps(result["input_parameters"]),
        predicted_class=result["predicted_class"],
        risk_category=result["risk_category"],
        probability=result["probability"],
        explanation_json=json.dumps(explanation) if explanation else None,
        explanation_method=explanation.get("method") if explanation else None,
        suggestions_json=json.dumps(suggestions),
        image_filename=image_filename,
    )
    db.session.add(prediction)
    db.session.commit()

    log_audit(
        "prediction_executed",
        "prediction",
        prediction.prediction_uid,
        details=f"Model={model.model_uid}, Version={model.version}",
    )

    response = prediction.to_dict()
    response["disclaimer"] = result["disclaimer"]
    return jsonify({"prediction": response}), 201


@predictions_bp.route("/predictions", methods=["GET"])
@token_required
def list_predictions():
    user = g.current_user
    patient_id = request.args.get("patient_id", type=int)
    risk_category = (request.args.get("risk_category") or "").strip().lower()
    search = (request.args.get("search") or "").strip().lower()

    query = Prediction.query
    if patient_id is not None:
        patient = db.session.get(Patient, patient_id)
        if not patient:
            return jsonify({"error": "Patient not found."}), 404
        if not can_access_patient(user, patient):
            return jsonify({"error": "Forbidden: unauthorized patient access."}), 403
        query = query.filter_by(patient_id=patient_id)

    preds = query.order_by(Prediction.created_at.desc()).all()
    preds = [p for p in preds if p.patient and can_access_patient(user, p.patient)]

    if risk_category:
        preds = [p for p in preds if risk_category in p.risk_category.lower()]
    if search:
        preds = [
            p
            for p in preds
            if search in p.prediction_uid.lower()
            or (p.patient and (search in p.patient.patient_uid.lower() or search in p.patient.full_name.lower()))
            or search in p.model_version.lower()
        ]
    return jsonify({"predictions": [p.to_dict() for p in preds]}), 200


@predictions_bp.route("/predictions/<int:prediction_id>", methods=["GET"])
@token_required
def get_prediction(prediction_id: int):
    pred = db.session.get(Prediction, prediction_id)
    if not pred:
        return jsonify({"error": "Prediction not found."}), 404
    if not pred.patient or not can_access_patient(g.current_user, pred.patient):
        return jsonify({"error": "Forbidden: unauthorized access to prediction record."}), 403
    return jsonify({"prediction": pred.to_dict()}), 200
