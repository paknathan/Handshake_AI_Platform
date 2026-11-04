from .base import Document, now


class Registration(Document):
    collection = "registrations"
    fields = ("id", "student_id", "event_id", "registered_at", "student", "event")
    defaults = {"registered_at": now}
    transient = ("student", "event")
