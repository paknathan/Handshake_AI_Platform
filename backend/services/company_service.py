"""Everything a company does: profile, jobs, applicants, browsing students, events."""
from datetime import date
from pathlib import Path

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, joinedload

from exceptions import NotFoundError
from models import Application, ApplicationStatus, Company, Event, Job, Registration, Student
from schemas import CompanyProfileUpdate, EventCreate, JobCreate
from services import storage
from services.profiles import apply_profile_updates
from utils.text import like_pattern

REQUIRED_PROFILE_FIELDS = {"name", "email"}  # NOT NULL columns


# ---------- profile ----------

def update_profile(db: Session, company: Company, data: CompanyProfileUpdate) -> Company:
    return apply_profile_updates(db, company, data.model_dump(exclude_unset=True), REQUIRED_PROFILE_FIELDS)


def set_logo(db: Session, company: Company, file_obj) -> Company:
    prefix = f"company_{company.id}_"
    new_url = storage.save_picture(file_obj, prefix)
    old_url = company.profile_picture
    company.profile_picture = new_url
    try:
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_picture(new_url, prefix)
        raise
    db.refresh(company)
    storage.delete_picture(old_url, prefix)
    return company


# ---------- jobs ----------

def create_job(db: Session, company: Company, data: JobCreate) -> Job:
    job = Job(
        company_id=company.id,
        title=data.title,
        category=data.category,
        posting_date=data.posting_date or date.today(),
        deadline=data.deadline,
        location=data.location,
        salary=data.salary,
        description=data.description,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def list_jobs_with_counts(db: Session, company_id: int) -> list[tuple[Job, int]]:
    """This company's jobs, newest first, each with its number of applicants."""
    stmt = (
        select(Job, func.count(Application.id))
        .outerjoin(Application, Application.job_id == Job.id)
        .where(Job.company_id == company_id)
        .group_by(Job.id)
        .order_by(Job.posting_date.desc(), Job.id.desc())
    )
    return [(job, count) for job, count in db.execute(stmt).all()]


def get_owned_job(db: Session, company_id: int, job_id: int) -> Job:
    job = db.get(Job, job_id)
    # 404 (not 403) for someone else's job, so a company can't probe which ids exist.
    if job is None or job.company_id != company_id:
        raise NotFoundError("Job not found")
    return job


# ---------- applicants ----------

def list_applicants(db: Session, company_id: int, job_id: int, status: ApplicationStatus | None = None) -> list[tuple[Application, bool]]:
    """Applicants to one of this company's jobs, newest first, each with whether a resume file exists."""
    get_owned_job(db, company_id, job_id)
    stmt = (
        select(Application)
        .where(Application.job_id == job_id)
        .options(joinedload(Application.student))
        .order_by(Application.applied_date.desc(), Application.id.desc())
    )
    if status:
        stmt = stmt.where(Application.status == status)
    return [(a, storage.resolve_resume_file(a.resume_path) is not None) for a in db.scalars(stmt)]


def get_owned_application(db: Session, company_id: int, application_id: int) -> Application:
    """The application, but only if it was submitted to one of THIS company's jobs."""
    application = db.scalar(
        select(Application)
        .join(Job, Application.job_id == Job.id)
        .where(Application.id == application_id, Job.company_id == company_id)
    )
    if application is None:
        raise NotFoundError("Application not found")
    return application


def set_application_status(db: Session, company_id: int, application_id: int, status: ApplicationStatus) -> tuple[Application, bool]:
    application = get_owned_application(db, company_id, application_id)
    application.status = status
    db.commit()
    db.refresh(application)
    return application, storage.resolve_resume_file(application.resume_path) is not None


def get_resume_file(db: Session, company_id: int, application_id: int) -> Path:
    application = get_owned_application(db, company_id, application_id)
    path = storage.resolve_resume_file(application.resume_path)
    if path is None:
        raise NotFoundError("Resume file not found")
    return path


# ---------- students ----------

def search_students(db: Session, q: str | None = None, major: str | None = None, skill: str | None = None) -> list[Student]:
    stmt = select(Student)
    if q:
        like = like_pattern(q)
        stmt = stmt.where(or_(Student.name.ilike(like, escape="\\"), Student.college_name.ilike(like, escape="\\")))
    if major:
        stmt = stmt.where(Student.major.ilike(like_pattern(major), escape="\\"))
    if skill:
        stmt = stmt.where(Student.skills.ilike(like_pattern(skill), escape="\\"))
    return list(db.scalars(stmt.order_by(Student.name.asc(), Student.id.asc())))


def get_student_for_company(db: Session, company_id: int, student_id: int) -> tuple[Student, bool]:
    """A student, plus whether this company may see their contact details: only if the
    student applied to one of its jobs or registered for one of its events."""
    student = db.get(Student, student_id)
    if student is None:
        raise NotFoundError("Student not found")
    applied = exists().where(
        Application.student_id == student_id, Application.job_id == Job.id, Job.company_id == company_id
    )
    registered = exists().where(
        Registration.student_id == student_id, Registration.event_id == Event.id, Event.company_id == company_id
    )
    contact_visible = bool(db.scalar(select(or_(applied, registered))))
    return student, contact_visible


# ---------- events ----------

def create_event(db: Session, company: Company, data: EventCreate) -> Event:
    event = Event(
        company_id=company.id,
        name=data.name,
        description=data.description,
        date=data.date,
        time=data.time,
        location=data.location,
        # Students are only blocked when a specific major is set, so a blank
        # eligibility is stored as the explicit "All majors".
        eligibility=data.eligibility or "All majors",
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def list_events_with_counts(db: Session, company_id: int) -> list[tuple[Event, int]]:
    stmt = (
        select(Event, func.count(Registration.id))
        .outerjoin(Registration, Registration.event_id == Event.id)
        .where(Event.company_id == company_id)
        .group_by(Event.id)
        .order_by(Event.date.asc(), Event.id.asc())
    )
    return [(event, count) for event, count in db.execute(stmt).all()]


def list_event_registrations(db: Session, company_id: int, event_id: int) -> list[Registration]:
    event = db.get(Event, event_id)
    if event is None or event.company_id != company_id:
        raise NotFoundError("Event not found")
    stmt = (
        select(Registration)
        .where(Registration.event_id == event_id)
        .options(joinedload(Registration.student))
        .order_by(Registration.registered_at.desc(), Registration.id.desc())
    )
    return list(db.scalars(stmt))
