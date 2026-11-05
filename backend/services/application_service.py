"""A student applying to jobs and tracking their applications."""
from datetime import date

from pymongo.database import Database

from core import db as store
from core.exceptions import BadRequestError
from models import Application, ApplicationStatus, Student
from services import job_service, storage
from services.loaders import attach_jobs


def apply_to_job(db: Database, student: Student, job_id: int, content_type: str | None, file_obj) -> Application:
    """Apply to a job. The order is deliberate: look the job up, then run the cheap checks (deadline, already
    applied, PDF type) BEFORE storing the resume, so a refused application never leaves a file behind. The unique
    (student, job) index is the last line of defence if the same student double-clicks: the loser gets the same
    "already applied" error and its stored file is removed.
    """
    job = job_service.get_job(db, job_id)

    if job.deadline and job.deadline < date.today():
        raise BadRequestError("Application deadline has passed")

    if store.exists(db, Application, {"student_id": student.id, "job_id": job.id}):
        raise BadRequestError("You already applied to this job")

    if content_type != "application/pdf":
        raise BadRequestError("Resume must be a PDF file")
    resume_path = storage.save_resume(db, file_obj, student.id, job.id)  # also checks size and PDF bytes

    try:
        application = store.insert(
            db, Application, student_id=student.id, job_id=job.id, resume_path=resume_path,
            status=ApplicationStatus.Pending,
        )
    except store.DuplicateKeyError:  # two clicks raced; the unique index decided
        storage.delete_resume(db, resume_path)
        raise BadRequestError("You already applied to this job")
    except Exception:
        storage.delete_resume(db, resume_path)  # don't leave an orphan file behind
        raise
    application.job = job
    return application


def list_student_applications(db: Database, student_id: int, status: ApplicationStatus | None = None) -> list[Application]:
    query: dict = {"student_id": student_id}
    if status:
        query["status"] = ApplicationStatus(status).value
    applications = store.find(db, Application, query, sort=[("applied_date", -1), ("_id", -1)])
    return attach_jobs(db, applications)
