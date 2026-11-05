"""
Browsing events and registering for them (the student's view).

Registering is asynchronous in the same way as applying: the API validates and publishes
`event.registration_created`, and the event worker writes the registration (`store_registration`).
"""
import logging
from datetime import date

from pymongo.database import Database

from core import db as store
from core.exceptions import BadRequestError, NotFoundError, ServiceUnavailableError
from messaging import PublishError, publish, topics
from messaging.events import parse_time, to_iso
from models import Event, Registration, Student
from services.loaders import attach_companies, attach_events

log = logging.getLogger("events")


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
    """Accept a registration. Checks eligibility (an event is open to everyone or to one major), then whether they
    are already registered, gives the registration its id, queues the event, and returns it. The event worker writes
    it to the database a moment later; the unique (student, event) index backs the duplicate check up when two
    requests arrive together."""
    event = get_event(db, event_id)

    if event.eligibility and event.eligibility != "All majors" and event.eligibility != student.major:
        raise BadRequestError(f"Not eligible -- this event requires major '{event.eligibility}'")

    if store.exists(db, Registration, {"student_id": student.id, "event_id": event.id}):
        raise BadRequestError("Already registered for this event")

    registration = Registration(id=store.next_id(db, Registration.collection), student_id=student.id,
                                event_id=event.id, registered_at=store.utcnow())
    try:
        publish(topics.EVENT_REGISTRATION_CREATED, registration.id, {
            "registration_id": registration.id, "student_id": student.id, "event_id": event.id,
            "registered_at": to_iso(registration.registered_at),
        })
    except PublishError as exc:
        log.error("could not queue registration: %s", exc)
        raise ServiceUnavailableError("We could not register you right now. Please try again in a moment.")
    registration.event = event
    return registration


def list_student_registrations(db: Database, student_id: int) -> list[Registration]:
    registrations = store.find(db, Registration, {"student_id": student_id}, sort=[("registered_at", -1), ("_id", -1)])
    return attach_events(db, registrations)


def store_registration(db: Database, payload: dict) -> None:
    """Write a registration from an `event.registration_created` event. Idempotent: the id comes from the event and a
    unique index allows one registration per (student, event), so a repeated event changes nothing."""
    try:
        store.insert(db, Registration, id=payload["registration_id"], student_id=payload["student_id"],
                     event_id=payload["event_id"], registered_at=parse_time(payload["registered_at"]))
        log.info("registration %s stored", payload["registration_id"])
    except store.DuplicateKeyError:
        log.info("registration %s already stored (duplicate event, or the student registered twice): ignored",
                 payload["registration_id"])
