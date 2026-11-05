"""Unit tests for the service-layer pieces, with no HTTP involved."""
import io
import os

import pytest

from core.config import settings
from core.exceptions import AuthenticationError, BadRequestError, DomainError, NotFoundError, PayloadTooLargeError
from helpers import PDF, PNG, uid
from services import preferences_service, security, storage
from core.db import contains


# ---------- utils ----------

@pytest.mark.parametrize("term", ["abc", "50%", "a_b", "a\\b", "", ".*", "(x", "[a-z]"])
def test_contains_matches_the_literal_text_case_insensitively(term):
    import re
    query = contains(term)
    pattern = re.compile(query["$regex"], re.I if "i" in query["$options"] else 0)
    assert pattern.search(f"xx {term} yy") and pattern.search(f"xx {term.upper()} yy")
    if term:
        assert not pattern.search("nothing like it")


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


# ---------- storage (GridFS) ----------

def test_save_and_delete_picture_only_for_the_owner(db_session):
    prefix = f"unit_{uid()}_"
    url = storage.save_picture(db_session, io.BytesIO(PNG), prefix)
    name = os.path.basename(url)
    assert url.startswith(storage.PICTURE_URL_PREFIX) and url.endswith(".png")
    assert storage.read_picture(db_session, name) == (PNG, "image/png")
    storage.delete_picture(db_session, url, "someone_else_")        # not the owner -> untouched
    assert storage.read_picture(db_session, name) is not None
    storage.delete_picture(db_session, url, prefix)
    assert storage.read_picture(db_session, name) is None
    storage.delete_picture(db_session, None, prefix)                 # tolerated
    storage.delete_picture(db_session, "elsewhere/x.png", prefix)    # not one of ours -> ignored


def test_save_picture_rejects_bad_type_and_size(db_session):
    with pytest.raises(BadRequestError):
        storage.save_picture(db_session, io.BytesIO(b"not an image"), "u_")
    with pytest.raises(PayloadTooLargeError):
        storage.save_picture(db_session, io.BytesIO(PNG[:8] + b"x" * settings.max_picture_bytes), "u_")


def test_save_resume_requires_real_pdf_bytes_and_a_size_limit(db_session):
    with pytest.raises(BadRequestError):
        storage.save_resume(db_session, io.BytesIO(b"definitely not a pdf"), 1, 1)
    with pytest.raises(PayloadTooLargeError):
        storage.save_resume(db_session, io.BytesIO(b"%PDF-" + b"x" * settings.max_resume_bytes), 1, 1)
    url = storage.save_resume(db_session, io.BytesIO(PDF), 7, 9)
    try:
        assert url.startswith(storage.RESUME_URL_PREFIX) and storage.read_resume(db_session, url) == PDF
        assert storage.resume_exists(db_session, url)
    finally:
        storage.delete_resume(db_session, url)
    assert storage.read_resume(db_session, url) is None and not storage.resume_exists(db_session, url)


@pytest.mark.parametrize("stored", [None, "", "..", "../../.env", "/etc/passwd", "uploads/resumes/../../../etc/passwd", "uploads/resumes/", "resumes/seed_resume_1.pdf"])
def test_a_stored_resume_path_can_only_name_a_stored_resume(db_session, stored):
    assert storage.read_resume(db_session, stored) is None and not storage.resume_exists(db_session, stored)


def test_resumes_and_pictures_are_separate_buckets(db_session):
    """A picture's file name can never be read back as a resume (resumes are private)."""
    url = storage.save_picture(db_session, io.BytesIO(PNG), f"unit_{uid()}_")
    try:
        assert storage.read_resume(db_session, url) is None
    finally:
        storage.delete_picture(db_session, url, os.path.basename(url).split("_")[0] + "_")


# ---------- preferences service (the same function the AI assistant tool will call) ----------

def test_load_preferences_for_unknown_or_unsaved_students(db_session):
    assert preferences_service.load_preferences(db_session, 99999999)["has_preferences"] is False
