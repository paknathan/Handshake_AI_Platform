"""A student applying to jobs and tracking their applications."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from exceptions import BadRequestError
from models import Application, ApplicationStatus, Job, Student
from services import job_service, storage


def apply_to_job(db: Session, student: Student, job_id: int, content_type: str | None, file_obj) -> Application:
    job = job_service.get_job(db, job_id)

    if job.deadline and job.deadline < date.today():
        raise BadRequestError("Application deadline has passed")

    already = db.scalar(select(Application.id).where(Application.student_id == student.id, Application.job_id == job.id))
    if already:
        raise BadRequestError("You already applied to this job")

    if content_type != "application/pdf":
        raise BadRequestError("Resume must be a PDF file")
    resume_path = storage.save_resume(file_obj, student.id, job.id)  # also checks size and PDF bytes

    application = Application(student_id=student.id, job_id=job.id, resume_path=resume_path, status=ApplicationStatus.Pending)
    db.add(application)
    try:
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_resume(resume_path)  # don't leave an orphan file behind
        raise
    db.refresh(application)
    return application


def list_student_applications(db: Session, student_id: int, status: ApplicationStatus | None = None) -> list[Application]:
    stmt = (
        select(Application)
        .where(Application.student_id == student_id)
        .options(joinedload(Application.job).joinedload(Job.company))
        .order_by(Application.applied_date.desc(), Application.id.desc())
    )
    if status:
        stmt = stmt.where(Application.status == status)
    return list(db.scalars(stmt))
