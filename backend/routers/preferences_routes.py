"""
Student preferences: saved job and event preferences, one set per student.

    GET    /students/me/preferences   always 200; has_preferences says whether anything is saved
    PUT    /students/me/preferences   replace the whole set (creates it if needed)
    DELETE /students/me/preferences   clear everything (idempotent)

load_preferences() is also meant to be reused by the AI assistant's
get_student_preferences tool, so both read preferences the same way.
"""
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth import get_current_student
from db import get_db
from models import Student, StudentPreferences
from schemas import PreferencesIn, PreferencesOut

router = APIRouter(prefix="/students/me/preferences", tags=["preferences"])

_LIST_FIELDS = ("job_categories", "job_cities", "job_keywords", "event_cities", "event_keywords")


def _to_out(row: StudentPreferences | None) -> dict:
    """The API/tool shape. With no row, everything is empty and has_preferences is false."""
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
    return {
        "has_preferences": has_any,
        **lists,
        "min_salary": row.min_salary,
        "remote_ok": row.remote_ok,
        "updated_at": row.updated_at,
    }


def load_preferences(db: Session, student_id: int) -> dict:
    """A student's preferences in the API shape (empty + has_preferences=False if none)."""
    row = db.query(StudentPreferences).filter(StudentPreferences.student_id == student_id).first()
    return _to_out(row)


def _apply(row: StudentPreferences, payload: PreferencesIn) -> None:
    row.job_categories = [c.value for c in payload.job_categories]
    row.job_cities = payload.job_cities
    row.job_keywords = payload.job_keywords
    row.min_salary = payload.min_salary
    row.remote_ok = payload.remote_ok
    row.event_cities = payload.event_cities
    row.event_keywords = payload.event_keywords


@router.get("", response_model=PreferencesOut)
def get_preferences(
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    return load_preferences(db, student.id)


@router.put("", response_model=PreferencesOut)
def save_preferences(
    payload: PreferencesIn,
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    row = db.query(StudentPreferences).filter(StudentPreferences.student_id == student.id).first()
    if row is None:
        row = StudentPreferences(student_id=student.id)
        db.add(row)
    _apply(row, payload)
    try:
        db.commit()
    except IntegrityError:
        # Two first-time saves raced and the other one won the unique
        # student_id slot; update that row instead.
        db.rollback()
        row = db.query(StudentPreferences).filter(StudentPreferences.student_id == student.id).one()
        _apply(row, payload)
        db.commit()
    db.refresh(row)
    return _to_out(row)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def clear_preferences(
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    db.query(StudentPreferences).filter(StudentPreferences.student_id == student.id).delete()
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
