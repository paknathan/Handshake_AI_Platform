"""
Server-side sessions, stored in MongoDB.

The browser holds only a random token (HttpOnly cookie). The database stores the SHA-256
of that token, so a leaked copy of the `sessions` collection cannot be used to log in.
Every session has an expiry; a TTL index (db.ensure_indexes) deletes expired ones, and
`lookup` also checks the expiry itself because the TTL reaper only runs about once a minute.
"""
import hashlib
import secrets
from datetime import timedelta

from pymongo.database import Database

from core import db as store
from core.config import settings


def _key(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create(db: Database, role: str, user_id: int) -> str:
    """Start a session and return the token to put in the cookie."""
    token = secrets.token_urlsafe(32)
    now = store.utcnow()
    db.sessions.insert_one({
        "_id": _key(token), "role": role, "user_id": user_id,
        "created_at": now, "expires_at": now + timedelta(seconds=settings.session_ttl_seconds),
    })
    return token


def lookup(db: Database, token: str | None) -> dict | None:
    """The live session for this token ({"role", "user_id", ...}), or None if missing or expired."""
    if not token:
        return None
    row = db.sessions.find_one({"_id": _key(token)})
    if row is None or row["expires_at"] <= store.utcnow():
        return None
    return row


def destroy(db: Database, token: str | None) -> None:
    if token:
        db.sessions.delete_one({"_id": _key(token)})
