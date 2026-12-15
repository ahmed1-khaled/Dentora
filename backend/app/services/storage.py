import io
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image

from ..config import settings

ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png"}
MEDIA_TYPES = {".jpg": "image/jpeg", ".png": "image/png"}


async def save_xray_image(file: UploadFile, doctor_id: int) -> str:
    """بتتحقق إن الملف صورة حقيقية (مش بس امتداد) وبتحفظه. بترجّع المسار النسبي."""
    max_bytes = settings.max_upload_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(413, f"File too large (max {settings.max_upload_mb} MB)")
    if not content:
        raise HTTPException(400, "Empty file")

    try:
        with Image.open(io.BytesIO(content)) as img:
            fmt = img.format
            img.verify()
    except Exception:
        raise HTTPException(400, "File is not a valid image")
    if fmt not in ALLOWED_FORMATS:
        raise HTTPException(400, "Only PNG and JPEG images are allowed")

    rel = Path(str(doctor_id)) / f"{uuid.uuid4().hex}{ALLOWED_FORMATS[fmt]}"
    abs_path = settings.upload_dir / rel
    abs_path.parent.mkdir(parents=True, exist_ok=True)
    abs_path.write_bytes(content)
    return rel.as_posix()


def delete_files(rel_paths: list[str]) -> None:
    for rel in rel_paths:
        try:
            (settings.upload_dir / rel).unlink(missing_ok=True)
        except OSError:
            pass
