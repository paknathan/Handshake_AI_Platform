"""Shared logic for 'update my profile' on both students and companies."""
from pymongo.database import Database

from core import db as store
from core.exceptions import BadRequestError


def apply_profile_updates(db: Database, entity, updates: dict, required_fields: set[str]):
    """Apply a partial update. Required fields can't be cleared (an explicit null would
    otherwise leave a nameless account), and a duplicate email is a clean 400. Nothing is
    changed unless the whole update is valid."""
    for field, value in updates.items():
        if value is None and field in required_fields:
            raise BadRequestError(f"{field} cannot be empty")
    try:
        store.update(db, entity, **updates)
    except store.DuplicateKeyError:
        raise BadRequestError("Email already registered")
    return entity
