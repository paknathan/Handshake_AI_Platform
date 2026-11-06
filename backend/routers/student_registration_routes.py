"""A student's event registrations (event-svc)."""
from fastapi import APIRouter, Depends
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_student
from models import Student
from schemas import RegistrationOut
from services import event_service

router = APIRouter(prefix="/students/me", tags=["events"])


@router.get("/registrations", response_model=list[RegistrationOut])
def list_my_registrations(
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return [RegistrationOut.from_registration(r) for r in event_service.list_student_registrations(db, student.id)]
