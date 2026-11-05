"""Browsing events and registering for them (the student's view)."""
from datetime import date

from pymongo.database import Database

from core import db as store
from core.exceptions import BadRequestError, NotFoundError
from models import Event, Registration, Student
from services.loaders import attach_companies, attach_events


def list_upcoming_events(db: Database, q: str | None = None) -> list[Event]:
    query: dict = {"date": {"$gte": store.day(date.today())}}
    if q:
        query["name"] = store.contains(q)
    events = store.find(db, Event, query, sort=[("date", 1), ("time", 1), ("_id", 1)])
    return attach_companies(db, events)


def get_event(db: Database, event_id: int) -> Event:
    event = store.get(db, Event, event_id)
    if event is None:
        raise NotFoundError("Event not found")
    attach_companies(db, [event])
    return event


def register_for_event(db: Database, student: Student, event_id: int) -> Registration:
    """Register a student for an event. Checks eligibility (an event is open to everyone or to one major), then
    whether they are already registered; the unique (student, event) index backs that check up when two requests
    arrive together.
    """
    event = get_event(db, event_id)

    # An event is open to everyone ("All majors" or blank) or to one specific major.
    if event.eligibility and event.eligibility != "All majors" and event.eligibility != student.major:
        raise BadRequestError(f"Not eligible -- this event requires major '{event.eligibility}'")

    if store.exists(db, Registration, {"student_id": student.id, "event_id": event.id}):
        raise BadRequestError("Already registered for this event")

    try:
        registration = store.insert(db, Registration, student_id=student.id, event_id=event.id)
    except store.DuplicateKeyError:
        raise BadRequestError("Already registered for this event")
    registration.event = event
    return registration


def list_student_registrations(db: Database, student_id: int) -> list[Registration]:
    registrations = store.find(db, Registration, {"student_id": student_id}, sort=[("registered_at", -1), ("_id", -1)])
    return attach_events(db, registrations)
