"""Events, as a logged-in student sees them: browse, details, register."""
from datetime import date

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
    # Optional extras, used by the assistant -- see event_service.list_upcoming_events
    city: str | None = Query(None, max_length=120, description="Match against the event location"),
    date_from: date | None = Query(None, description="On or after this date (YYYY-MM-DD)"),
    date_to: date | None = Query(None, description="On or before this date (YYYY-MM-DD)"),
    major: str | None = Query(None, max_length=100, description="Events that require this major, or are open to all"),
    limit: int = Query(0, ge=0, le=100, description="At most this many results (0 = all)"),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    events = event_service.list_upcoming_events(db, q, city=city, date_from=date_from, date_to=date_to, major=major, limit=limit)
    return [EventOut.from_event(e) for e in events]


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
