import uuid
from datetime import datetime, timezone
from flask import Blueprint, g, jsonify, request
from backend.extensions import db
from backend.models import Doctor, Hospital, Patient, User
from backend.services.auth_service import log_audit, roles_required, token_required

patients_bp = Blueprint("patients", __name__, url_prefix="/api")


def can_access_patient(user: User, patient: Patient) -> bool:
    if user.role == "administrator":
        return True
    if user.hospital_id is not None and patient.hospital_id is not None:
        if user.hospital_id != patient.hospital_id:
            return False
    if user.role == "doctor":
        doc = user.doctor_profile
        if doc and patient.assigned_doctor_id is not None:
            return patient.assigned_doctor_id == doc.id or patient.created_by_user_id == user.id
        return True
    if user.role == "laboratory_staff":
        return True
    return False


def _generate_patient_uid() -> str:
    year = datetime.now(timezone.utc).year
    return f"PAT-{year}-{uuid.uuid4().hex[:6].upper()}"


@patients_bp.route("/patients", methods=["POST"])
@roles_required("administrator", "doctor", "laboratory_staff")
def create_patient():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    if not full_name:
        return jsonify({"error": "Patient full_name is required."}), 400

    age = data.get("age")
    if age is not None and age != "":
        try:
            age = int(age)
            if age < 0 or age > 130:
                return jsonify({"error": "Age must be between 0 and 130."}), 400
        except (ValueError, TypeError):
            return jsonify({"error": "Age must be a valid integer."}), 400
    else:
        age = None

    user = g.current_user
    hospital_id = data.get("hospital_id") or user.hospital_id
    if hospital_id is None:
        default_hosp = Hospital.query.first()
        hospital_id = default_hosp.id if default_hosp else None

    assigned_doctor_id = data.get("assigned_doctor_id")
    if assigned_doctor_id is None and user.role == "doctor" and user.doctor_profile:
        assigned_doctor_id = user.doctor_profile.id
    if assigned_doctor_id is not None and not db.session.get(Doctor, assigned_doctor_id):
        return jsonify({"error": "Assigned doctor not found."}), 404

    patient_uid = (data.get("patient_uid") or _generate_patient_uid()).strip()
    if Patient.query.filter_by(patient_uid=patient_uid).first():
        patient_uid = _generate_patient_uid()

    patient = Patient(
        patient_uid=patient_uid,
        hospital_id=hospital_id,
        assigned_doctor_id=assigned_doctor_id,
        created_by_user_id=user.id,
        full_name=full_name,
        age=age,
        gender=(data.get("gender") or "").strip() or None,
        contact_phone=(data.get("contact_phone") or "").strip() or None,
        contact_email=(data.get("contact_email") or "").strip() or None,
        address=(data.get("address") or "").strip() or None,
        medical_history=(data.get("medical_history") or "").strip() or None,
        is_synthetic=bool(data.get("is_synthetic", True)),
    )
    db.session.add(patient)
    db.session.commit()
    log_audit("patient_created", "patient", patient.patient_uid)
    return jsonify({"patient": patient.to_dict()}), 201


@patients_bp.route("/patients", methods=["GET"])
@token_required
def list_patients():
    user = g.current_user
    search = (request.args.get("search") or "").strip().lower()
    gender = (request.args.get("gender") or "").strip().lower()
    doctor_id = request.args.get("doctor_id", type=int)

    query = Patient.query
    if user.role != "administrator":
        if user.hospital_id is not None:
            query = query.filter(
                (Patient.hospital_id == user.hospital_id) | (Patient.hospital_id.is_(None))
            )
        if user.role == "doctor" and user.doctor_profile:
            doc_id = user.doctor_profile.id
            query = query.filter(
                (Patient.assigned_doctor_id == doc_id)
                | (Patient.assigned_doctor_id.is_(None))
                | (Patient.created_by_user_id == user.id)
            )

    if gender:
        query = query.filter(db.func.lower(Patient.gender) == gender)
    if doctor_id:
        query = query.filter(Patient.assigned_doctor_id == doctor_id)

    patients = query.order_by(Patient.created_at.desc()).all()
    if search:
        patients = [
            p
            for p in patients
            if search in p.full_name.lower()
            or search in p.patient_uid.lower()
            or (p.contact_email and search in p.contact_email.lower())
        ]
    return jsonify({"patients": [p.to_dict() for p in patients]}), 200


@patients_bp.route("/patients/<int:patient_id>", methods=["GET"])
@token_required
def get_patient(patient_id: int):
    patient = db.session.get(Patient, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found."}), 404
    if not can_access_patient(g.current_user, patient):
        return jsonify({"error": "Forbidden: you do not have access to this patient record."}), 403
    return jsonify({"patient": patient.to_dict(include_relations=True)}), 200


@patients_bp.route("/patients/<int:patient_id>", methods=["PUT"])
@roles_required("administrator", "doctor", "laboratory_staff")
def update_patient(patient_id: int):
    patient = db.session.get(Patient, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found."}), 404
    if not can_access_patient(g.current_user, patient):
        return jsonify({"error": "Forbidden: you do not have access to this patient record."}), 403

    data = request.get_json(silent=True) or {}
    if "full_name" in data and (data["full_name"] or "").strip():
        patient.full_name = data["full_name"].strip()
    if "age" in data:
        if data["age"] is None or data["age"] == "":
            patient.age = None
        else:
            try:
                age = int(data["age"])
                if age < 0 or age > 130:
                    return jsonify({"error": "Age must be between 0 and 130."}), 400
                patient.age = age
            except (ValueError, TypeError):
                return jsonify({"error": "Age must be a valid integer."}), 400
    for field in ("gender", "contact_phone", "contact_email", "address", "medical_history"):
        if field in data:
            setattr(patient, field, (data[field] or "").strip() or None)
    if "assigned_doctor_id" in data:
        doc_id = data["assigned_doctor_id"]
        if doc_id is not None and not db.session.get(Doctor, doc_id):
            return jsonify({"error": "Assigned doctor not found."}), 404
        patient.assigned_doctor_id = doc_id

    db.session.commit()
    log_audit("patient_updated", "patient", patient.patient_uid)
    return jsonify({"patient": patient.to_dict(include_relations=True)}), 200


@patients_bp.route("/patients/<int:patient_id>", methods=["DELETE"])
@roles_required("administrator", "doctor")
def delete_patient(patient_id: int):
    patient = db.session.get(Patient, patient_id)
    if not patient:
        return jsonify({"error": "Patient not found."}), 404
    if not can_access_patient(g.current_user, patient):
        return jsonify({"error": "Forbidden: you do not have access to this patient record."}), 403
    uid = patient.patient_uid
    db.session.delete(patient)
    db.session.commit()
    log_audit("patient_deleted", "patient", uid)
    return jsonify({"message": "Patient deleted successfully."}), 200
