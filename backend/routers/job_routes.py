"""Jobs, as a logged-in student sees them: search, details, saved jobs (job-svc). Applying is in application_routes.py."""
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_student
from models import JobCategory, Student
from schemas import JobDetailOut, JobOut, SavedJobOut
from services import job_service, saved_service

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=list[JobOut])
def search_jobs(
    q: str | None = Query(None, description="Match against job title or company name"),
    category: JobCategory | None = Query(None, description="full_time | part_time | on_campus | internship"),
    city: str | None = Query(None, description="Filter by job location"),
    # The filters below are optional extras, used by the assistant (and handy for anyone) -- see job_service.search_jobs
    title: str | None = Query(None, max_length=150, description="Match against the job title only"),
    company: str | None = Query(None, max_length=150, description="Match against the company name only"),
    min_salary: Decimal | None = Query(None, ge=0, description="At least this salary"),
    skills: str | None = Query(None, max_length=200, description="Comma-separated; matches title or description"),
    deadline_before: date | None = Query(None, description="Deadline on or before this date (YYYY-MM-DD)"),
    remote: bool = Query(False, description="Only jobs whose location mentions remote"),
    open_only: bool = Query(False, description="Leave out jobs whose deadline has passed"),
    order: Literal["newest", "deadline"] = Query("newest", description="newest | deadline (soonest first)"),
    limit: int = Query(0, ge=0, le=100, description="At most this many results (0 = all)"),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    jobs = job_service.search_jobs(db, q, category, city, title=title, company=company, min_salary=min_salary,
                                   skills=skills, deadline_before=deadline_before, remote=remote,
                                   open_only=open_only, order=order, limit=limit)
    return [JobOut.from_job(j) for j in jobs]


@router.get("/saved", response_model=list[JobOut])
def list_saved_jobs(student: Student = Depends(get_current_student), db: Database = Depends(get_db)):
    """The logged-in student's saved jobs, most recently saved first. Declared before /{job_id} so it is matched first."""
    return [JobOut.from_job(j) for j in saved_service.list_saved_jobs(db, student.id)]


@router.get("/{job_id}", response_model=JobDetailOut)
def get_job_details(
    job_id: int,
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return JobDetailOut.from_job(job_service.get_job(db, job_id))


@router.post("/{job_id}/save", response_model=SavedJobOut)
def save_job(
    job_id: int,
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    """Save a job for the logged-in student (the assistant calls this after the student confirms)."""
    return SavedJobOut.from_job(saved_service.save_job(db, student.id, job_id))


@router.delete("/{job_id}/save", status_code=status.HTTP_204_NO_CONTENT)
def unsave_job(job_id: int, student: Student = Depends(get_current_student), db: Database = Depends(get_db)):
    """Remove a job from the logged-in student's saved jobs."""
    saved_service.unsave_job(db, student.id, job_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
