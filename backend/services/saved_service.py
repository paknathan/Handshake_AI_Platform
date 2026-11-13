"""A student's saved jobs: saved by the AI assistant's save_job_or_event tool or the Save button; listed and removed
by the student (the "saved items" in the frontend's Redux store)."""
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


def list_saved_jobs(db: Database, student_id: int) -> list[Job]:
    """The student's saved jobs, most recently saved first. A job deleted since is left out."""
    saved = store.find(db, SavedJob, {"student_id": student_id}, sort=[("saved_at", -1), ("_id", -1)])
    jobs = {j.id: j for j in store.find(db, Job, {"_id": {"$in": [s.job_id for s in saved]}})}
    ordered = [jobs[s.job_id] for s in saved if s.job_id in jobs]
    attach_companies(db, ordered)
    return ordered


def unsave_job(db: Database, student_id: int, job_id: int) -> None:
    """Remove a saved job. 404 if this student had not saved it."""
    result = db[SavedJob.collection].delete_one({"student_id": student_id, "job_id": job_id})
    if result.deleted_count == 0:
        raise NotFoundError(f"Job #{job_id} is not in your saved jobs.")
