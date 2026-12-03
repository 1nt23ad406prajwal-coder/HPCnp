import uuid
from flask import Blueprint, g, jsonify, request
from backend.extensions import db
from backend.models import AuditLog, Doctor, Hospital, User
from backend.services.auth_service import log_audit, roles_required, token_required

hospital_bp = Blueprint("hospital", __name__, url_prefix="/api")


@hospital_bp.route("/hospitals", methods=["GET"])
@token_required
def list_hospitals():
    user = g.current_user
    if user.role == "administrator":
        hospitals = Hospital.query.order_by(Hospital.id.asc()).all()
    elif user.hospital_id:
        hospitals = Hospital.query.filter_by(id=user.hospital_id).all()
    else:
        hospitals = []
    return jsonify({"hospitals": [h.to_dict() for h in hospitals]}), 200


@hospital_bp.route("/hospitals", methods=["POST"])
@roles_required("administrator")
def create_hospital():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Hospital name is required."}), 400
    code = (data.get("hospital_code") or f"HOSP-{uuid.uuid4().hex[:6].upper()}").strip()
    if Hospital.query.filter_by(hospital_code=code).first():
        return jsonify({"error": "Hospital code already exists."}), 409

    hospital = Hospital(
        hospital_code=code,
        name=name,
        contact_email=(data.get("contact_email") or "").strip() or None,
        contact_phone=(data.get("contact_phone") or "").strip() or None,
        address=(data.get("address") or "").strip() or None,
    )
    db.session.add(hospital)
    db.session.commit()
    log_audit("hospital_created", "hospital", hospital.id, details=f"Code={code}")
    return jsonify({"hospital": hospital.to_dict()}), 201


@hospital_bp.route("/hospitals/<int:hospital_id>", methods=["PUT"])
@roles_required("administrator")
def update_hospital(hospital_id: int):
    hospital = db.session.get(Hospital, hospital_id)
    if not hospital:
        return jsonify({"error": "Hospital not found."}), 404
    data = request.get_json(silent=True) or {}
    if "name" in data and (data["name"] or "").strip():
        hospital.name = data["name"].strip()
    if "contact_email" in data:
        hospital.contact_email = (data["contact_email"] or "").strip() or None
    if "contact_phone" in data:
        hospital.contact_phone = (data["contact_phone"] or "").strip() or None
    if "address" in data:
        hospital.address = (data["address"] or "").strip() or None
    db.session.commit()
    log_audit("hospital_updated", "hospital", hospital.id)
    return jsonify({"hospital": hospital.to_dict()}), 200


@hospital_bp.route("/doctors", methods=["GET"])
@token_required
def list_doctors():
    user = g.current_user
    query = Doctor.query
    if user.role != "administrator" and user.hospital_id is not None:
        query = query.filter_by(hospital_id=user.hospital_id)
    doctors = query.order_by(Doctor.full_name.asc()).all()
    return jsonify({"doctors": [d.to_dict() for d in doctors]}), 200


@hospital_bp.route("/doctors", methods=["POST"])
@roles_required("administrator")
def create_doctor():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    department = (data.get("department") or "Endocrinology").strip()
    hospital_id = data.get("hospital_id")
    if not full_name:
        return jsonify({"error": "Doctor full name is required."}), 400
    if not hospital_id:
        default_hosp = Hospital.query.first()
        if not default_hosp:
            return jsonify({"error": "No hospital exists. Create a hospital first."}), 400
        hospital_id = default_hosp.id
    elif not db.session.get(Hospital, hospital_id):
        return jsonify({"error": "Hospital not found."}), 404

    code = (data.get("doctor_code") or f"DOC-{uuid.uuid4().hex[:6].upper()}").strip()
    if Doctor.query.filter_by(doctor_code=code).first():
        return jsonify({"error": "Doctor code already exists."}), 409

    user_id = data.get("user_id")
    if user_id is not None:
        u = db.session.get(User, user_id)
        if not u:
            return jsonify({"error": "Linked user not found."}), 404

    doctor = Doctor(
        user_id=user_id,
        hospital_id=hospital_id,
        doctor_code=code,
        full_name=full_name,
        department=department,
        specialization=(data.get("specialization") or "").strip() or None,
        license_number=(data.get("license_number") or "").strip() or None,
        contact_phone=(data.get("contact_phone") or "").strip() or None,
    )
    db.session.add(doctor)
    db.session.commit()
    log_audit("doctor_created", "doctor", doctor.id, details=f"Code={code}")
    return jsonify({"doctor": doctor.to_dict()}), 201


@hospital_bp.route("/audit-logs", methods=["GET"])
@roles_required("administrator")
def list_audit_logs():
    limit = min(int(request.args.get("limit", 100)), 500)
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return jsonify({"audit_logs": [l.to_dict() for l in logs]}), 200
