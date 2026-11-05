"""A job posting (collection `jobs`) and the four job categories. `company` is filled in by the service when
needed; it is never stored.
"""
import enum

from .base import Document, now, today


class JobCategory(str, enum.Enum):
    full_time = "full_time"
    part_time = "part_time"
    on_campus = "on_campus"
    internship = "internship"


class Job(Document):
    collection = "jobs"
    fields = (
        "id", "company_id", "title", "posting_date", "deadline", "location", "salary",
        "description", "category", "created_at", "company",
    )
    date_fields = ("posting_date", "deadline")
    decimal_fields = ("salary",)
    enum_fields = {"category": JobCategory}
    defaults = {"posting_date": today, "created_at": now}
    transient = ("company",)   # filled in by the service, never stored
