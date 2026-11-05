"""
File storage for uploads: profile pictures/logos (public) and resumes (private).

Files live in MongoDB GridFS (two buckets, `pictures` and `resumes`), not on a pod's disk, so
every service replica sees the same files. All the rules about what may be uploaded, where it
is stored, and which stored path may be read back are here, so the rest of the app never
touches file storage directly.

The value kept on a document is still the path string Lab 1 used
('uploads/profile_pictures/3_ab12cd34.png', 'uploads/resumes/7_9_ef56ab78.pdf'); only the
file NAME is used for lookups, so no stored value can point anywhere else.
"""
import uuid
from pathlib import PurePosixPath

import gridfs
from pymongo.database import Database

from core.config import settings
from core.exceptions import BadRequestError, PayloadTooLargeError

PICTURE_URL_PREFIX = "uploads/profile_pictures/"
RESUME_URL_PREFIX = "uploads/resumes/"
PICTURES = "pictures"
RESUMES = "resumes"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"
PDF_SIGNATURE = b"%PDF-"
CONTENT_TYPES = {"png": "image/png", "jpg": "image/jpeg", "pdf": "application/pdf"}


def _read_limited(file_obj, max_bytes: int, too_large_message: str) -> bytes:
    # Read one byte past the limit so an oversized upload is detected without
    # loading an arbitrarily large file into memory.
    data = file_obj.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise PayloadTooLargeError(too_large_message)
    return data


def _bucket(db: Database, name: str) -> gridfs.GridFSBucket:
    return gridfs.GridFSBucket(db, bucket_name=name)


def _file_name(path: str | None) -> str:
    """Only the last path segment is ever used, so '../../.env' or '/etc/passwd' can't point elsewhere."""
    return PurePosixPath(path or "").name


def _put(db: Database, bucket: str, filename: str, data: bytes) -> None:
    content_type = CONTENT_TYPES[filename.rsplit(".", 1)[-1]]
    _bucket(db, bucket).upload_from_stream(filename, data, metadata={"contentType": content_type})


def _get(db: Database, bucket: str, filename: str | None) -> bytes | None:
    if not filename:
        return None
    try:
        return _bucket(db, bucket).open_download_stream_by_name(filename).read()
    except gridfs.errors.NoFile:
        return None


def _delete(db: Database, bucket: str, filename: str) -> None:
    for row in db[f"{bucket}.files"].find({"filename": filename}, {"_id": 1}):
        _bucket(db, bucket).delete(row["_id"])


def _exists(db: Database, bucket: str, filename: str) -> bool:
    return bool(filename) and db[f"{bucket}.files"].count_documents({"filename": filename}, limit=1) > 0


# ---------- pictures ----------

def save_picture(db: Database, file_obj, owner_prefix: str) -> str:
    """Validate and store a PNG/JPEG (checked by its bytes, not its declared type).
    Returns the path to keep on the document, e.g. 'uploads/profile_pictures/3_ab12cd34.png'."""
    data = _read_limited(file_obj, settings.max_picture_bytes, "Picture must be 2 MB or smaller")
    if data.startswith(PNG_SIGNATURE):
        ext = "png"
    elif data.startswith(JPEG_SIGNATURE):
        ext = "jpg"
    else:
        raise BadRequestError("Picture must be a PNG or JPEG image")
    filename = f"{owner_prefix}{uuid.uuid4().hex[:8]}.{ext}"
    _put(db, PICTURES, filename, data)
    return f"{PICTURE_URL_PREFIX}{filename}"


def read_picture(db: Database, filename: str) -> tuple[bytes, str] | None:
    """(bytes, content type) of a stored picture, or None. This is what the public /uploads/profile_pictures route serves."""
    data = _get(db, PICTURES, _file_name(filename))
    if data is None:
        return None
    return data, CONTENT_TYPES.get(filename.rsplit(".", 1)[-1], "application/octet-stream")


def delete_picture(db: Database, url_path: str | None, owner_prefix: str) -> None:
    """Remove a stored picture, but only if it is one of THIS owner's files --
    never delete something that merely sits in the same bucket."""
    if not url_path or not url_path.startswith(PICTURE_URL_PREFIX):
        return
    name = _file_name(url_path)
    if name.startswith(owner_prefix):
        _delete(db, PICTURES, name)


# ---------- resumes ----------

def save_resume(db: Database, file_obj, student_id: int, job_id: int) -> str:
    """Validate and store a PDF resume. Returns the path stored on the application."""
    data = _read_limited(file_obj, settings.max_resume_bytes, "Resume must be 10 MB or smaller")
    if not data.startswith(PDF_SIGNATURE):
        raise BadRequestError("Resume must be a PDF file")
    filename = f"{student_id}_{job_id}_{uuid.uuid4().hex[:8]}.pdf"
    _put(db, RESUMES, filename, data)
    return f"{RESUME_URL_PREFIX}{filename}"


def delete_resume(db: Database, url_path: str | None) -> None:
    if url_path and url_path.startswith(RESUME_URL_PREFIX):
        _delete(db, RESUMES, _file_name(url_path))


def resume_exists(db: Database, resume_path: str | None) -> bool:
    """Whether a real file is stored for this path (seeded applications have placeholder paths with none)."""
    return _exists(db, RESUMES, _file_name(resume_path))


def read_resume(db: Database, resume_path: str | None) -> bytes | None:
    return _get(db, RESUMES, _file_name(resume_path))
