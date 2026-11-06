"""A message for a student, such as "your application was reviewed" (collection `notifications`).
One per source event (a unique index on `event_id`), so a redelivered event cannot notify twice."""
from .base import Document, now


class Notification(Document):
    collection = "notifications"
    fields = ("id", "student_id", "event_id", "kind", "message", "application_id", "created_at")
    defaults = {"created_at": now}
