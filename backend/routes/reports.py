import io
from pathlib import Path
from flask import Blueprint, current_app, g, jsonify, send_file
from backend.extensions import db
from backend.models import Prediction
from backend.routes.patients import can_access_patient
from backend.services.auth_service import log_audit, token_required
from reports.report_generator import generate_prediction_pdf

reports_bp = Blueprint("reports", __name__, url_prefix="/api")


@reports_bp.route("/reports/<int:prediction_id>/pdf", methods=["GET"])
@token_required
def download_prediction_pdf(prediction_id: int):
    prediction = db.session.get(Prediction, prediction_id)
    if not prediction:
        return jsonify({"error": "Prediction record not found."}), 404
    if not prediction.patient or not can_access_patient(g.current_user, prediction.patient):
        return jsonify({"error": "Forbidden: unauthorized access to patient report."}), 403

    report_dir = Path(current_app.config["REPORT_STORAGE_DIR"])
    out_file = report_dir / f"{prediction.prediction_uid}_report.pdf"

    pdf_bytes = generate_prediction_pdf(
        prediction_data=prediction.to_dict(),
        patient_data=prediction.patient.to_dict(),
        lab_report_data=prediction.lab_report.to_dict() if prediction.lab_report else None,
        output_path=out_file,
    )
    log_audit("pdf_report_generated", "prediction", prediction.prediction_uid)

    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{prediction.prediction_uid}_diabetes_risk_report.pdf",
    )
