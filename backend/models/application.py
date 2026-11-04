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
