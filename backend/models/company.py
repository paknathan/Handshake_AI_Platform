"""A company account and profile (collection `companies`).
"""
from .base import Document, now


class Company(Document):
    collection = "companies"
    fields = (
        "id", "name", "email", "hashed_password", "location", "description", "contact_info",
        "profile_picture", "created_at",
    )
    defaults = {"created_at": now}
