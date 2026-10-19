"""
File storage for uploads: profile pictures/logos (public) and resumes (private).

All the rules about what may be uploaded, where it is written, and which stored
path may be read back are here, so the rest of the app never touches the
filesystem directly.
"""
import uuid
from pathlib import Path

from config import settings
from exceptions import BadRequestError, PayloadTooLargeError

PICTURE_URL_PREFIX = "uploads/profile_pictures/"
RESUME_URL_PREFIX = "uploads/resumes/"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"
PDF_SIGNATURE = b"%PDF-"


def _read_limited(file_obj, max_bytes: int, too_large_message: str) -> bytes:
    # Read one byte past the limit so an oversized upload is detected without
    # loading an arbitrarily large file into memory.
    data = file_obj.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise PayloadTooLargeError(too_large_message)
    return data


def _write(directory: Path, filename: str, data: bytes) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / filename).write_bytes(data)


# ---------- pictures ----------

def save_picture(file_obj, owner_prefix: str) -> str:
    """Validate and store a PNG/JPEG (checked by its bytes, not its declared type).
    Returns the URL path to keep in the database, e.g. 'uploads/profile_pictures/3_ab12cd34.png'."""
    data = _read_limited(file_obj, settings.max_picture_bytes, "Picture must be 2 MB or smaller")
    if data.startswith(PNG_SIGNATURE):
        ext = "png"
    elif data.startswith(JPEG_SIGNATURE):
        ext = "jpg"
    else:
        raise BadRequestError("Picture must be a PNG or JPEG image")
    filename = f"{owner_prefix}{uuid.uuid4().hex[:8]}.{ext}"
    _write(settings.picture_dir, filename, data)
    return f"{PICTURE_URL_PREFIX}{filename}"


def delete_picture(url_path: str | None, owner_prefix: str) -> None:
    """Remove a stored picture, but only if it is one of THIS owner's files --
    never delete something that merely sits in the same folder."""
    if not url_path or not url_path.startswith(PICTURE_URL_PREFIX):
        return
    name = Path(url_path).name
    if name.startswith(owner_prefix):
        (settings.picture_dir / name).unlink(missing_ok=True)


# ---------- resumes ----------

def save_resume(file_obj, student_id: int, job_id: int) -> str:
    """Validate and store a PDF resume. Returns the URL path stored on the application."""
    data = _read_limited(file_obj, settings.max_resume_bytes, "Resume must be 10 MB or smaller")
    if not data.startswith(PDF_SIGNATURE):
        raise BadRequestError("Resume must be a PDF file")
    filename = f"{student_id}_{job_id}_{uuid.uuid4().hex[:8]}.pdf"
    _write(settings.resume_dir, filename, data)
    return f"{RESUME_URL_PREFIX}{filename}"


def delete_resume(url_path: str | None) -> None:
    if url_path and url_path.startswith(RESUME_URL_PREFIX):
        (settings.resume_dir / Path(url_path).name).unlink(missing_ok=True)


def resolve_resume_file(resume_path: str | None) -> Path | None:
    """The absolute path of a stored resume if it is a real file directly inside
    the resumes folder, else None. Only the file NAME is used and the resolved
    path must sit in that folder itself, so no stored value (a '..' path, an
    absolute path, a symlink) can point anywhere else."""
    name = Path(resume_path or "").name
    if not name:
        return None
    base = settings.resume_dir.resolve()
    full = (base / name).resolve()
    if full.parent != base:
        return None
    return full if full.is_file() else None
