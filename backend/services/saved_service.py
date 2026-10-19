"""Saving a job for a student (used by the AI assistant's save_job_or_event tool)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from exceptions import BadRequestError, NotFoundError
from models import Job, SavedJob


def save_job(db: Session, student_id: int, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise NotFoundError(f"No job found with ID {job_id}.")
    already = db.scalar(select(SavedJob.id).where(SavedJob.student_id == student_id, SavedJob.job_id == job_id))
    if already:
        raise BadRequestError(f"Job #{job_id} is already saved.")
    db.add(SavedJob(student_id=student_id, job_id=job_id))
    db.commit()
    return job
