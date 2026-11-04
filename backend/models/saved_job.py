"""A job a student saved (via the AI assistant's save_job_or_event tool)."""
from .base import Document, now


class SavedJob(Document):
    collection = "saved_jobs"
    fields = ("id", "student_id", "job_id", "saved_at", "job")
    defaults = {"saved_at": now}
    transient = ("job",)
