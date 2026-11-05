"""Jobs, as a logged-in student sees them: search and details (job-svc). Applying is in application_routes.py."""
from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_student
from models import JobCategory, Student
from schemas import JobDetailOut, JobOut
from services import job_service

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
