from functools import wraps
from datetime import datetime, timezone
import jwt
from flask import current_app, g, request, jsonify
from backend.extensions import db
from backend.models import AuditLog, User, VALID_ROLES


def generate_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "iat": now,
        "exp": now + current_app.config["JWT_ACCESS_TOKEN_EXPIRES"],
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET_KEY"], algorithm="HS256")


def decode_token(token: str) -> dict:
    return jwt.decode(token, current_app.config["JWT_SECRET_KEY"], algorithms=["HS256"])


def log_audit(
    action: str,
    resource_type: str,
    resource_id=None,
    status: str = "success",
    details: str | None = None,
    user: User | None = None,
):
    """Record non-sensitive operational audit events in the database."""
    actor = user or getattr(g, "current_user", None)
    entry = AuditLog(
        user_id=actor.id if actor else None,
        username=actor.username if actor else None,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        status=status,
        ip_address=request.remote_addr if request else None,
        details=details,
    )
    db.session.add(entry)
    db.session.commit()


def token_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        token = None
        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1].strip()
        if not token:
            return jsonify({"error": "Authentication token is required."}), 401
        try:
            payload = decode_token(token)
            user_id = int(payload["sub"])
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Authentication token has expired."}), 401
        except Exception:
            return jsonify({"error": "Invalid authentication token."}), 401

        user = db.session.get(User, user_id)
        if not user or not user.is_active:
            return jsonify({"error": "User account is inactive or not found."}), 401
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def roles_required(*allowed_roles):
    invalid = [r for r in allowed_roles if r not in VALID_ROLES]
    if invalid:
        raise ValueError(f"Invalid roles specified: {invalid}")

    def decorator(fn):
        @wraps(fn)
        @token_required
        def wrapper(*args, **kwargs):
            user = g.current_user
            if user.role not in allowed_roles:
                log_audit(
                    action="unauthorized_access_attempt",
                    resource_type="endpoint",
                    resource_id=request.path,
                    status="denied",
                    details=f"Role '{user.role}' attempted access requiring {allowed_roles}",
                    user=user,
                )
                return (
                    jsonify(
                        {
                            "error": "Forbidden: insufficient role permissions.",
                            "required_roles": list(allowed_roles),
                            "current_role": user.role,
                        }
                    ),
                    403,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator
