"""
Applications (application-svc): a student applies to a job with a PDF resume and tracks
their applications. All the rules live in services/application_service.py.
"""
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_student
from models import ApplicationStatus, Student
from schemas import ApplicationOut
from services import application_service

router = APIRouter(tags=["applications"])


@router.post("/jobs/{job_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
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
