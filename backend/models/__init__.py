"""
SQLAlchemy models for the Handshake platform.

Week 2: replaces the Week 1 empty placeholder with the real schema
covering every entity in the Part A feature list.
"""
from .student import Student
from .company import Company
from .job import Job, JobCategory
from .application import Application, ApplicationStatus
from .event import Event
from .registration import Registration
from .preferences import StudentPreferences
from .saved_job import SavedJob

__all__ = [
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
]
