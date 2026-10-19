"""Shared logic for 'update my profile' on both students and companies."""
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from exceptions import BadRequestError


def apply_profile_updates(db: Session, entity, updates: dict, required_fields: set[str]):
    """Apply a partial update. Columns that are NOT NULL can't be cleared (an explicit
    null would otherwise reach MySQL and fail as a 500), and a duplicate email is a
    clean 400. Nothing is changed unless the whole update is valid."""
    for field, value in updates.items():
        if value is None and field in required_fields:
            raise BadRequestError(f"{field} cannot be empty")
    for field, value in updates.items():
        setattr(entity, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise BadRequestError("Email already registered")
    db.refresh(entity)
    return entity
