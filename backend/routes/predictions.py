import json
import uuid
from datetime import datetime, timezone
from flask import Blueprint, g, jsonify, request
from backend.extensions import db
from backend.models import Doctor, LabReport, MLModel, Patient, Prediction
from backend.routes.patients import can_access_patient
from backend.services.auth_service import log_audit, roles_required, token_required
from ml.predict import predict_single

predictions_bp = Blueprint("predictions", __name__, url_prefix="/api")


def _is_high_risk_result(risk_category: str, predicted_class: str, probability) -> bool:
    rc = (risk_category or "").lower()
    if "high" in rc:
        return True
    if probability is not None and float(probability) >= 0.65:
        return True
    if str(predicted_class) == "1" and (probability is None or float(probability) >= 0.5):
        return True
    return False


def _resolve_referral_doctor(patient: Patient, preferred_doctor_id=None):
    if preferred_doctor_id:
        doc = db.session.get(Doctor, int(preferred_doctor_id))
        if doc:
            return doc
    if patient.assigned_doctor_id:
        doc = db.session.get(Doctor, patient.assigned_doctor_id)
        if doc:
            return doc
    return Doctor.query.order_by(Doctor.id.asc()).first()


@predictions_bp.route("/predict", methods=["POST"])
@roles_required("user", "doctor")
def run_prediction():
    data = request.get_json(silent=True) or {}
    patient_id = data.get("patient_id")
    if not patient_id and g.current_user.role == "user":
        existing_self = Patient.query.filter_by(created_by_user_id=g.current_user.id).first()
        if existing_self:
            patient_id = existing_self.id
    if not patient_id:
        return jsonify({"error": "patient_id is required."}), 400
    patient = db.session.get(Patient, int(patient_id))
    if not patient:
        return jsonify({"error": "Patient not found."}), 404
    if not can_access_patient(g.current_user, patient):
        return jsonify({"error": "Forbidden: unauthorized access to patient record."}), 403

    # Optionally update user/patient details supplied during prediction input
    user_details = data.get("user_details")
    if isinstance(user_details, dict):
        if (user_details.get("full_name") or "").strip():
            patient.full_name = user_details["full_name"].strip()
        if user_details.get("age") not in (None, ""):
            try:
                patient.age = int(user_details["age"])
            except (ValueError, TypeError):
                return jsonify({"error": "Age in user_details must be an integer."}), 400
        for field in ("gender", "contact_phone", "medical_history"):
            if field in user_details and user_details[field] is not None:
                setattr(patient, field, str(user_details[field]).strip() or None)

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

    is_high = _is_high_risk_result(
        result["risk_category"], result["predicted_class"], result["probability"]
    )
    force_escalate = bool(data.get("request_doctor_review", False))
    escalated_doc = None
    escalation_status = "self_care"
    escalated_at = None

    if is_high or force_escalate:
        escalated_doc = _resolve_referral_doctor(patient, data.get("preferred_doctor_id"))
        if escalated_doc:
            patient.assigned_doctor_id = escalated_doc.id
            escalation_status = "pending_doctor_review"
            escalated_at = datetime.now(timezone.utc)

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
        escalated_to_doctor_id=escalated_doc.id if escalated_doc else None,
        escalation_status=escalation_status,
        escalated_at=escalated_at,
    )
    db.session.add(prediction)
    db.session.commit()

    log_audit(
        "prediction_executed",
        "prediction",
        prediction.prediction_uid,
        details=f"Model={model.model_uid}, Escalation={escalation_status}",
    )

    response = prediction.to_dict()
    response["disclaimer"] = result["disclaimer"]
    response["auto_escalated"] = bool(escalated_doc and is_high)
    return jsonify({"prediction": response}), 201


@predictions_bp.route("/predictions/<int:prediction_id>/escalate", methods=["POST"])
@roles_required("user", "doctor")
def escalate_prediction(prediction_id: int):
    pred = db.session.get(Prediction, prediction_id)
    if not pred:
        return jsonify({"error": "Prediction not found."}), 404
    if not pred.patient or not can_access_patient(g.current_user, pred.patient):
        return jsonify({"error": "Forbidden: unauthorized access."}), 403

    data = request.get_json(silent=True) or {}
    doc = _resolve_referral_doctor(pred.patient, data.get("doctor_id"))
    if not doc:
        return jsonify({"error": "No doctor profile available for referral."}), 404

    pred.patient.assigned_doctor_id = doc.id
    pred.escalated_to_doctor_id = doc.id
    pred.escalation_status = "pending_doctor_review"
    pred.escalated_at = datetime.now(timezone.utc)
    db.session.commit()

    log_audit("prediction_escalated", "prediction", pred.prediction_uid, details=f"Doctor={doc.doctor_code}")
    return jsonify({"prediction": pred.to_dict()}), 200


@predictions_bp.route("/predictions/<int:prediction_id>/review", methods=["POST"])
@roles_required("doctor")
def review_escalated_prediction(prediction_id: int):
    pred = db.session.get(Prediction, prediction_id)
    if not pred:
        return jsonify({"error": "Prediction not found."}), 404
    if not pred.patient or not can_access_patient(g.current_user, pred.patient):
        return jsonify({"error": "Forbidden: prediction is not assigned to you."}), 403

    data = request.get_json(silent=True) or {}
    notes = (data.get("doctor_notes") or "").strip()
    if not notes:
        return jsonify({"error": "doctor_notes cannot be empty."}), 400

    doc = g.current_user.doctor_profile
    pred.doctor_notes = notes
    pred.escalation_status = "reviewed"
    pred.reviewed_by_doctor_id = doc.id if doc else pred.escalated_to_doctor_id
    pred.reviewed_at = datetime.now(timezone.utc)
    db.session.commit()

    log_audit("prediction_reviewed_by_doctor", "prediction", pred.prediction_uid)
    return jsonify({"prediction": pred.to_dict()}), 200


@predictions_bp.route("/consultations", methods=["GET"])
@roles_required("doctor")
def list_doctor_consultations():
    doc = g.current_user.doctor_profile
    preds = Prediction.query.filter(
        Prediction.escalation_status.in_(["pending_doctor_review", "reviewed"])
    ).order_by(Prediction.created_at.desc()).all()

    filtered = []
    for p in preds:
        if (doc and p.escalated_to_doctor_id == doc.id) or (
            p.patient and can_access_patient(g.current_user, p.patient)
        ):
            filtered.append(p.to_dict())

    # Pending reviews first
    filtered.sort(key=lambda x: (0 if x["escalation_status"] == "pending_doctor_review" else 1))
    return jsonify({"consultations": filtered}), 200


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
