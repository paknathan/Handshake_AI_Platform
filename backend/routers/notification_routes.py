"""A student's notifications (student-svc). They are created asynchronously by the notification worker."""
from fastapi import APIRouter, Depends
from pymongo.database import Database

from core.db import get_db
from models import Student
from routers.dependencies import get_current_student
from schemas import NotificationOut
from services import notification_service

router = APIRouter(prefix="/students/me", tags=["students"])


@router.get("/notifications", response_model=list[NotificationOut])
def list_my_notifications(student: Student = Depends(get_current_student), db: Database = Depends(get_db)):
    return notification_service.list_notifications(db, student.id)
