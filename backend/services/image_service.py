import uuid
from pathlib import Path
from typing import Any, Dict
from PIL import Image
from werkzeug.utils import secure_filename

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def is_allowed_image(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_IMAGE_EXTENSIONS


def save_uploaded_image(
    file_storage, image_dir: str | Path, user_id: int
) -> Dict[str, Any]:
    """Validate an uploaded image with Pillow and save safely scoped to user_id."""
    original_name = secure_filename(file_storage.filename or "")
    if not original_name or not is_allowed_image(original_name):
        raise ValueError(
            "Only valid image files (.png, .jpg, .jpeg, .webp, .bmp) are permitted."
        )

    dest_dir = Path(image_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"u{user_id}_{uuid.uuid4().hex[:10]}_{original_name}"
    dest_path = dest_dir / safe_name
    file_storage.save(str(dest_path))

    try:
        with Image.open(dest_path) as img:
            img.verify()
        with Image.open(dest_path) as img2:
            width, height = img2.size
            fmt = img2.format
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise ValueError("Uploaded file is not a valid readable image.") from exc

    return {
        "image_filename": safe_name,
        "original_filename": original_name,
        "image_path": str(dest_path),
        "width": width,
        "height": height,
        "format": fmt,
        "size_bytes": dest_path.stat().st_size,
    }
