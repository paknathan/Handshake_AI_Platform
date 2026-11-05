"""Notifications for students. Written by the notification worker, read by the student."""
import logging

from pymongo.database import Database

from core import db as store
from models import Notification

log = logging.getLogger("notifications")


def record_status_change(db: Database, event_id: str, payload: dict) -> None:
    """The notification worker's job: tell the student their application changed status.
    Idempotent: there is one notification per source event, enforced by a unique index on `event_id`."""
    message = f"Your application for {payload['job_title']} at {payload['company_name']} is now {payload['status']}."
    try:
        store.insert(db, Notification, student_id=payload["student_id"], event_id=event_id,
                     kind="application_status", message=message, application_id=payload["application_id"])
    except store.DuplicateKeyError:
        log.info("notification for event %s already exists", event_id)


def list_notifications(db: Database, student_id: int) -> list[Notification]:
    """This student's notifications, newest first."""
    return store.find(db, Notification, {"student_id": student_id}, sort=[("_id", -1)])
