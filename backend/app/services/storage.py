import hashlib
from pathlib import Path
from typing import Tuple
import uuid

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

from app.core.config import settings

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MIME_MAP = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


async def validate_and_save_image(upload: UploadFile, subfolder: str = "uploads") -> Tuple[str, str, int, str, Path]:
    """
    Validate uploaded image by extension, max byte size, and Pillow image decoding.
    Returns (relative_path, mime_type, size_bytes, sha256_hash, absolute_path).
    """
    filename = upload.filename or "upload.jpg"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'. Allowed: JPG, JPEG, PNG, WebP.",
        )

    raw_bytes = await upload.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded image file is empty.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.",
        )

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    storage_root = settings.storage_path
    target_dir = (storage_root / subfolder).resolve()
    if not str(target_dir).startswith(str(storage_root.resolve())):
        raise HTTPException(status_code=400, detail="Invalid storage path.")
    target_dir.mkdir(parents=True, exist_ok=True)

    safe_name = f"{uuid.uuid4().hex}{ext}"
    abs_path = target_dir / safe_name
    abs_path.write_bytes(raw_bytes)

    try:
        with Image.open(abs_path) as img:
            img.verify()
        with Image.open(abs_path) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="File contents do not match an allowed image format (JPG, PNG, WebP).",
                )
            mime_type = MIME_MAP[fmt]
    except HTTPException:
        abs_path.unlink(missing_ok=True)
        raise
    except (UnidentifiedImageError, OSError):
        abs_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file.",
        )

    rel_path = f"{subfolder}/{safe_name}"
    return rel_path, mime_type, len(raw_bytes), sha256_hash, abs_path
