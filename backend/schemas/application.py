"""Applications: the student's list and the company's applicant view."""
from datetime import datetime
from pydantic import BaseModel
from models import ApplicationStatus
from .student import StudentSummaryOut


class ApplicationOut(BaseModel):
    id: int
    job_id: int
    job_title: str
    company_name: str
    status: str
    applied_date: datetime
    resume_path: str

    class Config:
        from_attributes = True

    @classmethod
    def from_application(cls, application):
        return cls(id=application.id, job_id=application.job_id, job_title=application.job.title,
                   company_name=application.job.company.name, status=application.status.value,
                   applied_date=application.applied_date, resume_path=application.resume_path)


class ApplicantOut(BaseModel):
    """One application as the owning company sees it."""
    application_id: int
    status: str
    applied_date: datetime
    # False for seeded applications, whose resume_path is a placeholder with
    # no file behind it -- lets the UI disable the preview button.
    resume_available: bool
    student: StudentSummaryOut

    @classmethod
    def from_application(cls, application, resume_available: bool):
        return cls(application_id=application.id, status=application.status.value,
                   applied_date=application.applied_date, resume_available=resume_available,
                   student=StudentSummaryOut.model_validate(application.student))


class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatus
