"""
A student's saved job and event preferences (one set per student).

`load_preferences` is the single way to read them -- the REST endpoint and the
AI assistant's get_student_preferences tool both use it, so they always agree.
"""
from pymongo.database import Database

from core import db as store
from models import StudentPreferences
from schemas import PreferencesIn

_LIST_FIELDS = ("job_categories", "job_cities", "job_keywords", "event_cities", "event_keywords")


def _to_dict(row: StudentPreferences | None) -> dict:
    """The API/tool shape. With no document, everything is empty and has_preferences is False."""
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


def _get_row(db: Database, student_id: int) -> StudentPreferences | None:
    return store.find_one(db, StudentPreferences, {"student_id": student_id})


def _values(payload: PreferencesIn) -> dict:
    return dict(
        job_categories=[c.value for c in payload.job_categories],
        job_cities=payload.job_cities,
        job_keywords=payload.job_keywords,
        min_salary=payload.min_salary,
        remote_ok=payload.remote_ok,
        event_cities=payload.event_cities,
        event_keywords=payload.event_keywords,
        updated_at=store.utcnow(),
    )


def load_preferences(db: Database, student_id: int) -> dict:
    """A student's preferences in the API shape (empty + has_preferences=False if none saved)."""
    return _to_dict(_get_row(db, student_id))


def save_preferences(db: Database, student_id: int, payload: PreferencesIn) -> dict:
    """Replace the student's whole set of preferences (creating it if needed)."""
    values = _values(payload)
    row = _get_row(db, student_id)
    if row is None:
        try:
            row = store.insert(db, StudentPreferences, student_id=student_id, **values)
        except store.DuplicateKeyError:
            # Two first-time saves raced and the other one won the unique student_id slot; update that one.
            row = _get_row(db, student_id)
            store.update(db, row, **values)
    else:
        store.update(db, row, **values)
    return _to_dict(row)


def clear_preferences(db: Database, student_id: int) -> None:
    db[StudentPreferences.collection].delete_many({"student_id": student_id})
