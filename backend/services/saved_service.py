"""Saving a job for a student (used by the AI assistant's save_job_or_event tool)."""
from pymongo.database import Database

from core import db as store
from core.exceptions import BadRequestError, NotFoundError
from models import Job, SavedJob
from services.loaders import attach_companies


def save_job(db: Database, student_id: int, job_id: int) -> Job:
    """Save a job for a student. Used only by the assistant's save tool, after the student has confirmed."""
    job = store.get(db, Job, job_id)
    if job is None:
        raise NotFoundError(f"No job found with ID {job_id}.")
    attach_companies(db, [job])
    if store.exists(db, SavedJob, {"student_id": student_id, "job_id": job_id}):
        raise BadRequestError(f"Job #{job_id} is already saved.")
    try:
        store.insert(db, SavedJob, student_id=student_id, job_id=job_id)
    except store.DuplicateKeyError:
        raise BadRequestError(f"Job #{job_id} is already saved.")
    return job
