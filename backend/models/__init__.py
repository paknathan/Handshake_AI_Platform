"""
Document types for the Handshake platform (MongoDB).

Lab 2 replaced the SQLAlchemy tables with plain document classes that keep the
same attribute names, so schemas and services read `student.name` or
`application.job.company.name` exactly as before.
"""
from .base import Document
from .student import Student
from .company import Company
from .job import Job, JobCategory
from .application import Application, ApplicationStatus
from .event import Event
from .registration import Registration
from .preferences import StudentPreferences
from .saved_job import SavedJob
from .notification import Notification

__all__ = [
    "Document",
    "Student",
    "Company",
    "Job",
    "JobCategory",
    "Application",
    "ApplicationStatus",
    "Event",
    "Registration",
    "StudentPreferences",
    "SavedJob",
    "Notification",
]
