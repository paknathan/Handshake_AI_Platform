"""Events, as a logged-in student sees them: browse, details, register."""
from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_student
from models import Student
from schemas import EventDetailOut, EventOut, RegistrationOut
from services import event_service

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=list[EventOut])
def search_events(
    q: str | None = Query(None, description="Match against event name"),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return [EventOut.from_event(e) for e in event_service.list_upcoming_events(db, q)]


@router.get("/{event_id}", response_model=EventDetailOut)
def get_event_details(
    event_id: int,
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return EventDetailOut.from_event(event_service.get_event(db, event_id))


@router.post("/{event_id}/register", response_model=RegistrationOut, status_code=status.HTTP_202_ACCEPTED)
def register_for_event(
    event_id: int,
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return RegistrationOut.from_registration(event_service.register_for_event(db, student, event_id))
