import json
import uuid
from datetime import datetime, timezone
from flask import Blueprint, g, jsonify, request
from backend.extensions import db
from backend.models import LabReport, Patient
from backend.routes.patients import can_access_patient
from backend.services.auth_service import log_audit, roles_required, token_required

lab_reports_bp = Blueprint("lab_reports", __name__, url_prefix="/api")


def _parse_test_date(raw_date):
    if not raw_date:
        return datetime.now(timezone.utc)
    if isinstance(raw_date, str):
        cleaned = raw_date.strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(cleaned)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            pass
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
    raise ValueError("Invalid test_date format. Use ISO format (YYYY-MM-DD).")


@lab_reports_bp.route("/lab-reports", methods=["POST"])
@roles_required("user", "doctor")
def create_lab_report():
    data = request.get_json(silent=True) or {}
    patient_id = data.get("patient_id")
    if not patient_id:
        return jsonify({"error": "patient_id is required."}), 400
    patient = db.session.get(Patient, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found."}), 404
    if not can_access_patient(g.current_user, patient):
        return jsonify({"error": "Forbidden: cannot add lab report for unauthorized patient."}), 403

    parameters = data.get("parameters")
    if not isinstance(parameters, dict) or len(parameters) == 0:
        return jsonify({"error": "At least one measured laboratory parameter is required."}), 400

    # Never invent missing values: keep only explicitly provided non-empty parameters
    cleaned_params = {}
    for k, v in parameters.items():
        key = str(k).strip()
        if not key or v is None or v == "":
            continue
        if isinstance(v, (int, float)):
            cleaned_params[key] = v
        else:
            try:
                cleaned_params[key] = float(v)
            except (ValueError, TypeError):
                cleaned_params[key] = str(v).strip()

    if not cleaned_params:
        return jsonify({"error": "Laboratory parameters cannot all be empty."}), 400

    try:
        test_date = _parse_test_date(data.get("test_date"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    test_name = (data.get("test_name") or "Blood Glucose & Metabolic Panel").strip()
    units = data.get("units") if isinstance(data.get("units"), dict) else {}
    reference_ranges = (
        data.get("reference_ranges") if isinstance(data.get("reference_ranges"), dict) else {}
    )

    report = LabReport(
        report_uid=f"LAB-{uuid.uuid4().hex[:8].upper()}",
        patient_id=patient.id,
        entered_by_user_id=g.current_user.id,
        test_date=test_date,
        test_name=test_name,
        parameters_json=json.dumps(cleaned_params),
        units_json=json.dumps(units),
        reference_ranges_json=json.dumps(reference_ranges),
        image_filename=(data.get("image_filename") or "").strip() or None,
        notes=(data.get("notes") or "").strip() or None,
    )
    db.session.add(report)
    db.session.commit()
    log_audit("lab_report_created", "lab_report", report.report_uid)
    return jsonify({"lab_report": report.to_dict()}), 201


@lab_reports_bp.route("/lab-reports", methods=["GET"])
@token_required
def list_lab_reports():
    user = g.current_user
    patient_id = request.args.get("patient_id", type=int)
    query = LabReport.query
    if patient_id is not None:
        patient = db.session.get(Patient, patient_id)
        if not patient:
            return jsonify({"error": "Patient not found."}), 404
        if not can_access_patient(user, patient):
            return jsonify({"error": "Forbidden: unauthorized patient access."}), 403
        query = query.filter_by(patient_id=patient_id)

    reports = query.order_by(LabReport.test_date.desc()).all()
    reports = [r for r in reports if r.patient and can_access_patient(user, r.patient)]
    return jsonify({"lab_reports": [r.to_dict() for r in reports]}), 200


@lab_reports_bp.route("/lab-reports/<int:report_id>", methods=["GET"])
@token_required
def get_lab_report(report_id: int):
    report = db.session.get(LabReport, report_id)
    if not report:
        return jsonify({"error": "Lab report not found."}), 404
    if not report.patient or not can_access_patient(g.current_user, report.patient):
        return jsonify({"error": "Forbidden: unauthorized access to lab report."}), 403
    return jsonify({"lab_report": report.to_dict()}), 200
