"""A student account and profile (collection `students`). The password is stored only as a bcrypt hash.
"""
from .base import Document, now


class Student(Document):
    collection = "students"
    fields = (
        "id", "name", "email", "hashed_password", "college_name", "date_of_birth", "city", "state",
        "country", "career_objective", "degree", "major", "graduation_year", "cgpa", "experience",
        "skills", "profile_picture", "phone", "created_at",
    )
    date_fields = ("date_of_birth",)
    defaults = {"created_at": now}
