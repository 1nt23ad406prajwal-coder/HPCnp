import os
from pathlib import Path
from flask import Blueprint, current_app, g, jsonify, request, send_from_directory
from backend.models import LabReport, Prediction
from backend.routes.patients import can_access_patient
from backend.services.auth_service import log_audit, roles_required, token_required
from backend.services.image_service import save_uploaded_image

uploads_bp = Blueprint("uploads", __name__, url_prefix="/api")


@uploads_bp.route("/uploads/image", methods=["POST"])
@roles_required("user", "doctor")
def upload_image():
    if "image" not in request.files and "file" not in request.files:
        return jsonify({"error": "Image file field 'image' is required."}), 400
    file_obj = request.files.get("image") or request.files.get("file")
    if not file_obj or not file_obj.filename:
        return jsonify({"error": "No image file selected."}), 400

    try:
        meta = save_uploaded_image(
            file_obj, current_app.config["IMAGE_UPLOAD_FOLDER"], g.current_user.id
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Image upload failed: {exc}"}), 500

    log_audit(
        "image_uploaded",
        "image",
        meta["image_filename"],
        details=f"Format={meta['format']}, Size={meta['width']}x{meta['height']}",
    )
    return (
        jsonify(
            {
                "image_filename": meta["image_filename"],
                "original_filename": meta["original_filename"],
                "width": meta["width"],
                "height": meta["height"],
                "format": meta["format"],
                "size_bytes": meta["size_bytes"],
                "image_url": f"/api/uploads/images/{meta['image_filename']}",
            }
        ),
        201,
    )


@uploads_bp.route("/uploads/images/<path:filename>", methods=["GET"])
@token_required
def get_uploaded_image(filename: str):
    safe_name = os.path.basename(filename)
    user = g.current_user

    # Enforce strict per-user authorization:
    # Either filename was uploaded by this user (prefix u<id>_) OR linked to an accessible patient record
    allowed = safe_name.startswith(f"u{user.id}_")
    if not allowed:
        linked_lab = LabReport.query.filter_by(image_filename=safe_name).first()
        if linked_lab and linked_lab.patient and can_access_patient(user, linked_lab.patient):
            allowed = True
    if not allowed:
        linked_pred = Prediction.query.filter_by(image_filename=safe_name).first()
        if linked_pred and linked_pred.patient and can_access_patient(user, linked_pred.patient):
            allowed = True

    if not allowed:
        return jsonify({"error": "Forbidden: unauthorized access to image."}), 403

    img_dir = Path(current_app.config["IMAGE_UPLOAD_FOLDER"])
    target = img_dir / safe_name
    if not target.exists():
        return jsonify({"error": "Image not found."}), 404
    return send_from_directory(str(img_dir), safe_name)
