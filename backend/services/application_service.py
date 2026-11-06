"""
A student applying to jobs and tracking their applications.

Applying is asynchronous. The API validates the request, stores the resume file, and publishes an
`application.created` event; the application worker later writes the application to the database
(`store_application`). So the API's job is "accept and queue", and the worker's is "make it so".
Both halves are here, side by side, so you can read the whole flow in one file.
"""
import logging
from datetime import date

from pymongo.database import Database

from core import db as store
from core.exceptions import BadRequestError, NotFoundError, ServiceUnavailableError
from messaging import PublishError, publish, topics
from messaging.events import parse_time, to_iso
from models import Application, ApplicationStatus, Student
from services import job_service, storage
from services.loaders import attach_jobs

log = logging.getLogger("applications")


def _queue(db: Database, topic: str, application_id: int, payload: dict, undo_file: str | None) -> None:
    """Publish; if Kafka cannot take it, remove the file we just stored and tell the client to retry."""
    try:
        publish(topic, application_id, payload)
    except PublishError as exc:
        log.error("could not queue %s: %s", topic, exc)
        storage.delete_resume(db, undo_file)
        raise ServiceUnavailableError("We could not accept your application right now. Please try again in a moment.")


# ---------- the API side: validate, store the file, queue the event ----------

def apply_to_job(db: Database, student: Student, job_id: int, content_type: str | None, file_obj) -> Application:
    """Accept an application. The order is deliberate: look the job up, then run the cheap checks (deadline,
    already applied, PDF type) BEFORE storing the resume, so a refused application never leaves a file behind.
    The application gets its id now (the worker will use it), the event is queued, and the caller gets the
    application back as 'Pending'. It reaches the database a moment later, written by the application worker."""
    job = job_service.get_job(db, job_id)

    if job.deadline and job.deadline < date.today():
        raise BadRequestError("Application deadline has passed")

    if store.exists(db, Application, {"student_id": student.id, "job_id": job.id}):
        raise BadRequestError("You already applied to this job")

    if content_type != "application/pdf":
        raise BadRequestError("Resume must be a PDF file")
    resume_path = storage.save_resume(db, file_obj, student.id, job.id)  # also checks size and PDF bytes

    application = Application(id=store.next_id(db, Application.collection), student_id=student.id, job_id=job.id,
                              resume_path=resume_path, status=ApplicationStatus.Pending, applied_date=store.utcnow())
    _queue(db, topics.APPLICATION_CREATED, application.id, {
        "application_id": application.id, "student_id": student.id, "job_id": job.id,
        "resume_path": resume_path, "applied_at": to_iso(application.applied_date),
    }, undo_file=resume_path)
    application.job = job
    return application


def replace_resume(db: Database, student: Student, application_id: int, content_type: str | None, file_obj) -> Application:
    """Replace the resume of one of the student's own applications. Same pattern: store the new file, queue an
    `application.updated` event; the worker switches the application to it and deletes the old file."""
    application = store.get(db, Application, application_id)
    if application is None or application.student_id != student.id:
        raise NotFoundError("Application not found")  # someone else's application looks the same as a missing one
    if content_type != "application/pdf":
        raise BadRequestError("Resume must be a PDF file")
    new_path = storage.save_resume(db, file_obj, student.id, application.job_id)
    _queue(db, topics.APPLICATION_UPDATED, application.id, {
        "application_id": application.id, "student_id": student.id,
        "resume_path": new_path, "previous_resume_path": application.resume_path,
    }, undo_file=new_path)
    application.resume_path = new_path
    attach_jobs(db, [application])
    return application


def list_student_applications(db: Database, student_id: int, status: ApplicationStatus | None = None) -> list[Application]:
    query: dict = {"student_id": student_id}
    if status:
        query["status"] = ApplicationStatus(status).value
    applications = store.find(db, Application, query, sort=[("applied_date", -1), ("_id", -1)])
    return attach_jobs(db, applications)


# ---------- the worker side: make it so, safely, however many times the event arrives ----------

def store_application(db: Database, payload: dict) -> None:
    """Write an application from an `application.created` event. Idempotent in two ways: the document id comes from the
    event, and a unique index allows one application per (student, job). Receiving the event again changes nothing."""
    application_id, student_id, job_id = payload["application_id"], payload["student_id"], payload["job_id"]
    try:
        store.insert(db, Application, id=application_id, student_id=student_id, job_id=job_id,
                     resume_path=payload["resume_path"], status=ApplicationStatus.Pending,
                     applied_date=parse_time(payload["applied_at"]))
        log.info("application %s stored (student %s, job %s)", application_id, student_id, job_id)
    except store.DuplicateKeyError:
        existing = store.find_one(db, Application, {"student_id": student_id, "job_id": job_id})
        if existing is not None and existing.id == application_id:
            log.info("application %s was already stored: duplicate event ignored", application_id)
        else:
            # A different request already applied for this student and job: keep that one, drop this copy's file.
            log.warning("application %s dropped: student %s already applied to job %s", application_id, student_id, job_id)
            storage.delete_resume(db, payload["resume_path"])


def store_replaced_resume(db: Database, payload: dict) -> None:
    """Apply an `application.updated` event: point the application at the new resume and delete the old file.
    Setting a value is idempotent, and so is deleting a file that is already gone."""
    application = store.get(db, Application, payload["application_id"])
    if application is None:
        raise LookupError(f"application {payload['application_id']} does not exist (yet)")  # retried, then dead-lettered
    if application.resume_path != payload["resume_path"]:
        store.update(db, application, resume_path=payload["resume_path"])
    if payload["previous_resume_path"] != payload["resume_path"]:
        storage.delete_resume(db, payload["previous_resume_path"])
