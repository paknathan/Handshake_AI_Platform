"""
Applications (application-svc): a student applies to a job with a PDF resume, replaces a resume, and tracks
their applications. All the rules live in services/application_service.py.

Applying and replacing a resume answer 202 Accepted, not 201 Created: the request has been validated and queued
on Kafka, and the application worker writes it to the database a moment later.
"""
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_student
from models import ApplicationStatus, Student
from schemas import ApplicationOut
from services import application_service

router = APIRouter(tags=["applications"])


@router.post("/jobs/{job_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_202_ACCEPTED)
def apply_to_job(
    job_id: int,
    resume: UploadFile = File(...),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    application = application_service.apply_to_job(db, student, job_id, resume.content_type, resume.file)
    return ApplicationOut.from_application(application)


@router.get("/students/me/applications", response_model=list[ApplicationOut])
def list_my_applications(
    status_filter: ApplicationStatus | None = Query(None, alias="status", description="Pending | Reviewed | Declined"),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    applications = application_service.list_student_applications(db, student.id, status_filter)
    return [ApplicationOut.from_application(a) for a in applications]


@router.put("/students/me/applications/{application_id}/resume", response_model=ApplicationOut,
            status_code=status.HTTP_202_ACCEPTED)
def replace_resume(
    application_id: int,
    resume: UploadFile = File(...),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    application = application_service.replace_resume(db, student, application_id, resume.content_type, resume.file)
    return ApplicationOut.from_application(application)
