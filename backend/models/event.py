"""An event a company hosts (collection `events`). `eligibility` is a major, or "All majors".
"""
from .base import Document, now


class Event(Document):
    collection = "events"
    fields = (
        "id", "company_id", "name", "description", "date", "time", "location", "eligibility",
        "created_at", "company",
    )
    date_fields = ("date",)
    time_fields = ("time",)
    defaults = {"created_at": now}
    transient = ("company",)
