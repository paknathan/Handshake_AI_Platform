"""Pydantic request/response models, split by domain. Everything public is re-exported here,
so callers can simply `from schemas import StudentSignup`."""
from .auth import StudentSignup, StudentLogin, StudentOut, CompanySignup, CompanyLogin, CompanyOut
from .company import CompanyProfileOut, CompanyProfileUpdate
from .student import StudentProfileOut, StudentProfileUpdate, StudentSummaryOut, StudentPublicOut, StudentWithSkillsOut, CompanyStudentView, NotificationOut
from .job import JobOut, JobDetailOut, JobCreate, CompanyJobOut, SavedJobOut
from .application import ApplicationOut, ApplicantOut, ApplicationStatusUpdate
from .event import EventOut, EventDetailOut, RegistrationOut, EventCreate, CompanyEventOut, EventRegistrantOut
from .preferences import PreferencesIn, PreferencesOut
from .assistant import AssistantChatRequest, AssistantChatResponse, AssistantConfirmRequest, PendingAction

__all__ = [
    "StudentSignup",
    "StudentLogin",
    "StudentOut",
    "CompanySignup",
    "CompanyLogin",
    "CompanyOut",
    "CompanyProfileOut",
    "CompanyProfileUpdate",
    "StudentProfileOut",
    "StudentProfileUpdate",
    "StudentSummaryOut",
    "StudentPublicOut",
    "StudentWithSkillsOut",
    "CompanyStudentView",
    "NotificationOut",
    "JobOut",
    "JobDetailOut",
    "JobCreate",
    "CompanyJobOut",
    "SavedJobOut",
    "ApplicationOut",
    "ApplicantOut",
    "ApplicationStatusUpdate",
    "EventOut",
    "EventDetailOut",
    "RegistrationOut",
    "EventCreate",
    "CompanyEventOut",
    "EventRegistrantOut",
    "PreferencesIn",
    "PreferencesOut",
    "AssistantChatRequest",
    "AssistantChatResponse",
    "AssistantConfirmRequest",
    "PendingAction",
]
