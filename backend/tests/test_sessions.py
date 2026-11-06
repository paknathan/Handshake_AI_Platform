"""Server-side sessions: stored in MongoDB, hashed, HttpOnly, and they expire."""
from datetime import timedelta

from helpers import PASSWORD, signup_student, student_client

from core.config import settings
from core.db import utcnow


def _only_session(db_session, user_id):
    # ids are per collection, so a company can share a number with a student: filter on the role too
    rows = list(db_session.sessions.find({"user_id": user_id, "role": "student"}))
    assert len(rows) == 1, rows
    return rows[0]


def test_login_sets_an_httponly_cookie_and_stores_only_a_hash(make_client, db_session):
    c = make_client()
    s = signup_student(c)
    token = c.cookies.get(settings.session_cookie_name)
    assert token and len(token) >= 40
    row = _only_session(db_session, s["id"])
    assert row["role"] == "student" and row["_id"] != token           # the raw token is never stored
    assert row["expires_at"] > utcnow() and row["expires_at"] - row["created_at"] == timedelta(seconds=settings.session_ttl_seconds)
    set_cookie = c.post("/auth/student/login", json={"email": s["email"], "password": PASSWORD}).headers["set-cookie"].lower()
    assert "httponly" in set_cookie and "samesite=lax" in set_cookie


def test_an_expired_session_is_rejected_even_before_the_ttl_reaper_removes_it(make_client, db_session):
    c, s = student_client(make_client)
    assert c.get("/students/me/profile").status_code == 200
    db_session.sessions.update_one({"user_id": s["id"], "role": "student"}, {"$set": {"expires_at": utcnow() - timedelta(seconds=1)}})
    assert c.get("/students/me/profile").status_code == 401
    assert c.get("/auth/me").status_code == 401


def test_logout_deletes_the_session_server_side(make_client, db_session):
    c, s = student_client(make_client)
    token = c.cookies.get(settings.session_cookie_name)
    assert c.post("/auth/logout").status_code == 200
    assert db_session.sessions.count_documents({"user_id": s["id"], "role": "student"}) == 0
    c.cookies.set(settings.session_cookie_name, token)                # replaying the old cookie must not work
    assert c.get("/students/me/profile").status_code == 401


def test_a_forged_or_unknown_token_is_not_a_login(make_client):
    c = make_client()
    c.cookies.set(settings.session_cookie_name, "not-a-real-token")
    assert c.get("/students/me/profile").status_code == 401


def test_a_session_for_one_role_does_not_open_the_other(make_client):
    c, _ = student_client(make_client)
    assert c.get("/companies/me/profile").status_code == 401


def test_sessions_expire_through_a_ttl_index(db_session):
    indexes = db_session.sessions.index_information()
    ttl = [i for i in indexes.values() if i.get("expireAfterSeconds") == 0 and i["key"] == [("expires_at", 1)]]
    assert ttl, indexes
