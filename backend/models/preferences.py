"""A student's saved job and event preferences (collection `student_preferences`).
"""
from .base import Document, now


class StudentPreferences(Document):
    """A student's saved job and event preferences (at most one document each).

    Lists are stored as arrays so values may safely contain commas (e.g. a city like
    "Washington, D.C."). Uniqueness per student is enforced by a unique index on student_id.
    """
    collection = "student_preferences"
    fields = (
        "id", "student_id", "job_categories", "job_cities", "job_keywords", "min_salary", "remote_ok",
        "event_cities", "event_keywords", "updated_at",
    )
    decimal_fields = ("min_salary",)
    defaults = {
        "job_categories": list, "job_cities": list, "job_keywords": list,
        "event_cities": list, "event_keywords": list, "updated_at": now,
    }
