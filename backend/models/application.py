"""A student's application to a job (collection `applications`). One per (student, job): a unique index in
db.ensure_indexes enforces it. `resume_path` names a file in GridFS (see services/storage.py).
"""
import enum

from .base import Document, now


class ApplicationStatus(str, enum.Enum):
    Pending = "Pending"
    Reviewed = "Reviewed"
    Declined = "Declined"


class Application(Document):
    collection = "applications"
    fields = ("id", "student_id", "job_id", "resume_path", "status", "applied_date", "student", "job")
    enum_fields = {"status": ApplicationStatus}
    defaults = {"status": ApplicationStatus.Pending, "applied_date": now}
    transient = ("student", "job")
