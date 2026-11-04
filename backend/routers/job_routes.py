"""Jobs, as a logged-in student sees them: search, details, and applying with a PDF resume."""
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from pymongo.database import Database

from db import get_db
from dependencies import get_current_student
from models import JobCategory, Student
from schemas import ApplicationOut, JobDetailOut, JobOut
from services import application_service, job_service

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=list[JobOut])
def search_jobs(
    q: str | None = Query(None, description="Match against job title or company name"),
    category: JobCategory | None = Query(None, description="full_time | part_time | on_campus | internship"),
    city: str | None = Query(None, description="Filter by job location"),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return [JobOut.from_job(j) for j in job_service.search_jobs(db, q, category, city)]


@router.get("/{job_id}", response_model=JobDetailOut)
def get_job_details(
    job_id: int,
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return JobDetailOut.from_job(job_service.get_job(db, job_id))


@router.post("/{job_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def apply_to_job(
    job_id: int,
    resume: UploadFile = File(...),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    application = application_service.apply_to_job(db, student, job_id, resume.content_type, resume.file)
    return ApplicationOut.from_application(application)
