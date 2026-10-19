"""Unit tests for the service-layer pieces, with no HTTP involved."""
import io
import os

import pytest

from config import settings
from exceptions import AuthenticationError, BadRequestError, DomainError, NotFoundError, PayloadTooLargeError
from helpers import PDF, PNG, uid
from services import preferences_service, security, storage
from utils.text import like_pattern


# ---------- utils ----------

@pytest.mark.parametrize("term,expected", [
    ("abc", "%abc%"), ("50%", "%50\\%%"), ("a_b", "%a\\_b%"), ("a\\b", "%a\\\\b%"), ("", "%%"),
])
def test_like_pattern_escapes_wildcards(term, expected):
    assert like_pattern(term) == expected


# ---------- exceptions ----------

@pytest.mark.parametrize("cls,code", [(BadRequestError, 400), (AuthenticationError, 401), (NotFoundError, 404), (PayloadTooLargeError, 413)])
def test_each_domain_error_maps_to_its_status_code(cls, code):
    err = cls("msg")
    assert isinstance(err, DomainError) and err.status_code == code and err.message == "msg"


# ---------- security ----------

def test_password_hashing_round_trip():
    hashed = security.hash_password("Password123!")
    assert hashed != "Password123!" and hashed.startswith("$2")
    assert security.verify_password("Password123!", hashed) is True
    assert security.verify_password("wrong", hashed) is False


# ---------- storage ----------

def test_save_and_delete_picture_only_for_the_owner():
    prefix = f"unit_{uid()}_"
    url = storage.save_picture(io.BytesIO(PNG), prefix)
    path = settings.picture_dir / os.path.basename(url)
    assert url.startswith(storage.PICTURE_URL_PREFIX) and url.endswith(".png") and path.is_file()
    storage.delete_picture(url, "someone_else_")        # not the owner -> untouched
    assert path.is_file()
    storage.delete_picture(url, prefix)
    assert not path.exists()
    storage.delete_picture(None, prefix)                 # tolerated
    storage.delete_picture("elsewhere/x.png", prefix)    # not one of ours -> ignored


def test_save_picture_rejects_bad_type_and_size():
    with pytest.raises(BadRequestError):
        storage.save_picture(io.BytesIO(b"not an image"), "u_")
    with pytest.raises(PayloadTooLargeError):
        storage.save_picture(io.BytesIO(PNG[:8] + b"x" * settings.max_picture_bytes), "u_")


def test_save_resume_requires_real_pdf_bytes_and_a_size_limit():
    with pytest.raises(BadRequestError):
        storage.save_resume(io.BytesIO(b"definitely not a pdf"), 1, 1)
    with pytest.raises(PayloadTooLargeError):
        storage.save_resume(io.BytesIO(b"%PDF-" + b"x" * settings.max_resume_bytes), 1, 1)
    url = storage.save_resume(io.BytesIO(PDF), 7, 9)
    try:
        assert url.startswith(storage.RESUME_URL_PREFIX) and storage.resolve_resume_file(url).read_bytes() == PDF
    finally:
        storage.delete_resume(url)
    assert storage.resolve_resume_file(url) is None


@pytest.mark.parametrize("stored", [None, "", "..", "../../.env", "/etc/passwd", "uploads/resumes/../../../etc/passwd", "uploads/resumes/", "resumes/seed_resume_1.pdf"])
def test_resolve_resume_file_never_leaves_the_folder(stored):
    assert storage.resolve_resume_file(stored) is None


def test_resolve_resume_file_ignores_symlinks_and_directories():
    settings.resume_dir.mkdir(parents=True, exist_ok=True)
    link = settings.resume_dir / f"evil_{uid()}.pdf"
    folder = settings.resume_dir / f"dir_{uid()}.pdf"
    os.symlink("/etc/hosts", link)
    folder.mkdir()
    try:
        assert storage.resolve_resume_file(link.name) is None      # points outside the folder
        assert storage.resolve_resume_file(folder.name) is None    # a directory, not a file
    finally:
        link.unlink(missing_ok=True)
        folder.rmdir()


# ---------- preferences service (the same function the AI assistant tool will call) ----------

def test_load_preferences_for_unknown_or_unsaved_students(db_session):
    assert preferences_service.load_preferences(db_session, 99999999)["has_preferences"] is False
