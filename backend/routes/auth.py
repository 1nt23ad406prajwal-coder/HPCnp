import re
import uuid
from datetime import datetime, timezone
from flask import Blueprint, g, jsonify, request
from backend.extensions import db
from backend.models import Doctor, Hospital, Patient, User, VALID_ROLES
from backend.services.auth_service import generate_token, log_audit, roles_required, token_required

auth_bp = Blueprint("auth", __name__, url_prefix="/api")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    full_name = (data.get("full_name") or "").strip()
    requested_role = (data.get("role") or "user").strip().lower()

    if not username or len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters."}), 400
    if not email or not EMAIL_RE.match(email):
        return jsonify({"error": "Valid email address is required."}), 400
    if not full_name:
        return jsonify({"error": "Full name is required."}), 400
    if not password or len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400
    if requested_role not in VALID_ROLES:
        return jsonify({"error": f"Invalid role. Allowed: {list(VALID_ROLES)}"}), 400

    if User.query.filter((User.username == username) | (User.email == email)).first():
        return jsonify({"error": "Username or email is already registered."}), 409

    hospital_id = data.get("hospital_id")
    if hospital_id is None:
        default_hospital = Hospital.query.first()
        hospital_id = default_hospital.id if default_hospital else None

    user = User(
        username=username,
        email=email,
        full_name=full_name,
        role=requested_role,
        hospital_id=hospital_id,
        is_active=True,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    if requested_role == "doctor" and hospital_id is not None:
        doc_code = f"DOC-{user.id:04d}"
        doctor = Doctor(
            user_id=user.id,
            hospital_id=hospital_id,
            doctor_code=doc_code,
            full_name=full_name,
            department=(data.get("department") or "Endocrinology").strip(),
            specialization=(data.get("specialization") or "Diabetology").strip(),
        )
        db.session.add(doctor)
    elif requested_role == "user":
        year = datetime.now(timezone.utc).year
        self_patient = Patient(
            patient_uid=f"PAT-{year}-{uuid.uuid4().hex[:6].upper()}",
            hospital_id=hospital_id,
            created_by_user_id=user.id,
            full_name=full_name,
            contact_email=email,
            is_synthetic=True,
        )
        db.session.add(self_patient)

    db.session.commit()
    token = generate_token(user)
    log_audit("user_registered", "user", user.id, details=f"Role={user.role}", user=user)

    return jsonify({"message": "User registered successfully.", "token": token, "user": user.to_dict()}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get("username") or data.get("email") or "").strip()
    password = data.get("password") or ""
    expected_role = (data.get("expected_role") or "").strip().lower()

    if not identifier or not password:
        return jsonify({"error": "Username/email and password are required."}), 400

    user = User.query.filter(
        (User.username == identifier) | (User.email == identifier.lower())
    ).first()
    if not user or not user.check_password(password):
        log_audit("login_failed", "user", identifier, status="failed", details="Invalid credentials")
        return jsonify({"error": "Invalid username/email or password."}), 401

    if not user.is_active:
        return jsonify({"error": "Account is deactivated."}), 403

    if expected_role and expected_role in VALID_ROLES and user.role != expected_role:
        return (
            jsonify(
                {
                    "error": f"This account is registered as '{user.role}'. Please sign in through the {user.role.title()} Login tab."
                }
            ),
            403,
        )

    token = generate_token(user)
    log_audit("user_login", "user", user.id, user=user)
    return jsonify({"message": "Login successful.", "token": token, "user": user.to_dict()}), 200


@auth_bp.route("/logout", methods=["POST"])
@token_required
def logout():
    log_audit("user_logout", "user", g.current_user.id, user=g.current_user)
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/me", methods=["GET"])
@token_required
def get_current_user():
    return jsonify({"user": g.current_user.to_dict()}), 200


@auth_bp.route("/users", methods=["GET"])
@roles_required("doctor")
def list_users():
    users = User.query.order_by(User.created_at.desc()).all()
    return jsonify({"users": [u.to_dict() for u in users]}), 200


@auth_bp.route("/users/<int:user_id>/role", methods=["PUT"])
@roles_required("doctor")
def update_user_role(user_id: int):
    target_user = db.session.get(User, user_id)
    if not target_user:
        return jsonify({"error": "User not found."}), 404
    data = request.get_json(silent=True) or {}
    new_role = (data.get("role") or "").strip().lower()
    if new_role not in VALID_ROLES:
        return jsonify({"error": f"Invalid role. Allowed: {list(VALID_ROLES)}"}), 400
    target_user.role = new_role
    if "is_active" in data:
        target_user.is_active = bool(data["is_active"])
    db.session.commit()
    log_audit(
        "user_role_updated",
        "user",
        target_user.id,
        details=f"New role={new_role}, active={target_user.is_active}",
    )
    return jsonify({"user": target_user.to_dict()}), 200
