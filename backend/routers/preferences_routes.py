"""
Student preferences.

    GET    /students/me/preferences   always 200; has_preferences says whether anything is saved
    PUT    /students/me/preferences   replace the whole set (creates it if needed)
    DELETE /students/me/preferences   clear everything (idempotent)
"""
from fastapi import APIRouter, Depends, Response, status
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_student
from models import Student
from schemas import PreferencesIn, PreferencesOut
from services import preferences_service

router = APIRouter(prefix="/students/me/preferences", tags=["preferences"])


@router.get("", response_model=PreferencesOut)
def get_preferences(student: Student = Depends(get_current_student), db: Database = Depends(get_db)):
    return preferences_service.load_preferences(db, student.id)


@router.put("", response_model=PreferencesOut)
def save_preferences(payload: PreferencesIn, student: Student = Depends(get_current_student), db: Database = Depends(get_db)):
    return preferences_service.save_preferences(db, student.id, payload)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def clear_preferences(student: Student = Depends(get_current_student), db: Database = Depends(get_db)):
    preferences_service.clear_preferences(db, student.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
