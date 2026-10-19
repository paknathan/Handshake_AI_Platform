"""
A student's saved job and event preferences (one set per student).

`load_preferences` is the single way to read them -- the REST endpoint and the
AI assistant's get_student_preferences tool both use it, so they always agree.
"""
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import StudentPreferences
from schemas import PreferencesIn

_LIST_FIELDS = ("job_categories", "job_cities", "job_keywords", "event_cities", "event_keywords")


def _to_dict(row: StudentPreferences | None) -> dict:
    """The API/tool shape. With no row, everything is empty and has_preferences is False."""
    if row is None:
        return {
            "has_preferences": False,
            "job_categories": [], "job_cities": [], "job_keywords": [],
            "min_salary": None, "remote_ok": None,
            "event_cities": [], "event_keywords": [],
            "updated_at": None,
        }
    lists = {f: list(getattr(row, f) or []) for f in _LIST_FIELDS}
    has_any = any(lists.values()) or row.min_salary is not None or row.remote_ok is not None
    return {"has_preferences": has_any, **lists, "min_salary": row.min_salary, "remote_ok": row.remote_ok, "updated_at": row.updated_at}


def _get_row(db: Session, student_id: int) -> StudentPreferences | None:
    return db.scalar(select(StudentPreferences).where(StudentPreferences.student_id == student_id))


def _apply(row: StudentPreferences, payload: PreferencesIn) -> None:
    row.job_categories = [c.value for c in payload.job_categories]
    row.job_cities = payload.job_cities
    row.job_keywords = payload.job_keywords
    row.min_salary = payload.min_salary
    row.remote_ok = payload.remote_ok
    row.event_cities = payload.event_cities
    row.event_keywords = payload.event_keywords


def load_preferences(db: Session, student_id: int) -> dict:
    """A student's preferences in the API shape (empty + has_preferences=False if none saved)."""
    return _to_dict(_get_row(db, student_id))


def save_preferences(db: Session, student_id: int, payload: PreferencesIn) -> dict:
    """Replace the student's whole set of preferences (creating it if needed)."""
    row = _get_row(db, student_id)
    if row is None:
        row = StudentPreferences(student_id=student_id)
        db.add(row)
    _apply(row, payload)
    try:
        db.commit()
    except IntegrityError:
        # Two first-time saves raced and the other one won the unique student_id slot; update that row.
        db.rollback()
        row = _get_row(db, student_id)
        _apply(row, payload)
        db.commit()
    db.refresh(row)
    return _to_dict(row)


def clear_preferences(db: Session, student_id: int) -> None:
    db.execute(delete(StudentPreferences).where(StudentPreferences.student_id == student_id))
    db.commit()
