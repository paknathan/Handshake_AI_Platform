"""Browsing events and registering for them (the student's view)."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager, joinedload

from exceptions import BadRequestError, NotFoundError
from models import Event, Registration, Student
from utils.text import like_pattern


def list_upcoming_events(db: Session, q: str | None = None) -> list[Event]:
    stmt = select(Event).join(Event.company).options(contains_eager(Event.company)).where(Event.date >= date.today())
    if q:
        stmt = stmt.where(Event.name.ilike(like_pattern(q), escape="\\"))
    return list(db.scalars(stmt.order_by(Event.date.asc(), Event.time.asc(), Event.id.asc())))


def get_event(db: Session, event_id: int) -> Event:
    event = db.scalar(select(Event).options(joinedload(Event.company)).where(Event.id == event_id))
    if event is None:
        raise NotFoundError("Event not found")
    return event


def register_for_event(db: Session, student: Student, event_id: int) -> Registration:
    event = get_event(db, event_id)

    # An event is open to everyone ("All majors" or blank) or to one specific major.
    if event.eligibility and event.eligibility != "All majors" and event.eligibility != student.major:
        raise BadRequestError(f"Not eligible -- this event requires major '{event.eligibility}'")

    already = db.scalar(select(Registration.id).where(Registration.student_id == student.id, Registration.event_id == event.id))
    if already:
        raise BadRequestError("Already registered for this event")

    registration = Registration(student_id=student.id, event_id=event.id)
    db.add(registration)
    db.commit()
    db.refresh(registration)
    return registration


def list_student_registrations(db: Session, student_id: int) -> list[Registration]:
    stmt = (
        select(Registration)
        .where(Registration.student_id == student_id)
        .options(joinedload(Registration.event))
        .order_by(Registration.registered_at.desc(), Registration.id.desc())
    )
    return list(db.scalars(stmt))
