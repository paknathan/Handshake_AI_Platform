"""A student's registration for an event (collection `registrations`). One per (student, event), enforced by a
unique index.
"""
from .base import Document, now


class Registration(Document):
    collection = "registrations"
    fields = ("id", "student_id", "event_id", "registered_at", "student", "event")
    defaults = {"registered_at": now}
    transient = ("student", "event")
