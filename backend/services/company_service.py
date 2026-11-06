"""Everything a company does: profile, jobs, applicants, browsing students, events."""
import logging
from datetime import date

from pymongo.database import Database

from core import db as store
from core.exceptions import NotFoundError
from models import Application, ApplicationStatus, Company, Event, Job, Registration, Student
from messaging import PublishError, publish, topics
from schemas import CompanyProfileUpdate, EventCreate, JobCreate
from services import storage
from services.loaders import attach_students, count_by
from services.profiles import apply_profile_updates

REQUIRED_PROFILE_FIELDS = {"name", "email"}

log = logging.getLogger("company")


def _announce(topic: str, key, payload: dict) -> None:
    """Tell the workers about a change that is ALREADY saved. If Kafka is down the change still stands (the company
    must not lose its work), and the missed event is logged. A real system would use a transactional outbox here."""
    try:
        publish(topic, key, payload)
    except PublishError as exc:
        log.error("change saved, but %s could not be announced: %s", topic, exc)


# ---------- profile ----------

def update_profile(db: Database, company: Company, data: CompanyProfileUpdate) -> Company:
    return apply_profile_updates(db, company, data.model_dump(exclude_unset=True), REQUIRED_PROFILE_FIELDS)


def set_logo(db: Database, company: Company, file_obj) -> Company:
    """Replace a company's logo (same order as student_service.set_profile_picture: new file, switch, delete old)."""
    prefix = f"company_{company.id}_"
    new_url = storage.save_picture(db, file_obj, prefix)
    old_url = company.profile_picture
    try:
        store.update(db, company, profile_picture=new_url)
    except Exception:
        storage.delete_picture(db, new_url, prefix)
        raise
    storage.delete_picture(db, old_url, prefix)
    return company


# ---------- jobs ----------

def create_job(db: Database, company: Company, data: JobCreate) -> Job:
    """Post a job as this company. The posting date defaults to today. Announces `job.created` so the job-index worker
    can add it to the search index."""
    job = store.insert(
        db, Job,
        company_id=company.id,
        title=data.title,
        category=data.category,
        posting_date=data.posting_date or date.today(),
        deadline=data.deadline,
        location=data.location,
        salary=data.salary,
        description=data.description,
    )
    _announce(topics.JOB_CREATED, job.id, {"job_id": job.id, "company_id": company.id})
    return job


def list_jobs_with_counts(db: Database, company_id: int) -> list[tuple[Job, int]]:
    """This company's jobs, newest first, each with its number of applicants."""
    jobs = store.find(db, Job, {"company_id": company_id}, sort=[("posting_date", -1), ("_id", -1)])
    counts = count_by(db, Application.collection, "job_id", [j.id for j in jobs])
    return [(job, counts[job.id]) for job in jobs]


def get_owned_job(db: Database, company_id: int, job_id: int) -> Job:
    job = store.get(db, Job, job_id)
    # 404 (not 403) for someone else's job, so a company can't probe which ids exist.
    if job is None or job.company_id != company_id:
        raise NotFoundError("Job not found")
    return job


# ---------- applicants ----------

def list_applicants(db: Database, company_id: int, job_id: int, status: ApplicationStatus | None = None) -> list[tuple[Application, bool]]:
    """Applicants to one of this company's jobs, newest first, each with whether a resume file exists."""
    get_owned_job(db, company_id, job_id)
    query: dict = {"job_id": job_id}
    if status:
        query["status"] = ApplicationStatus(status).value
    applications = store.find(db, Application, query, sort=[("applied_date", -1), ("_id", -1)])
    attach_students(db, applications)
    return [(a, storage.resume_exists(db, a.resume_path)) for a in applications]


def get_owned_application(db: Database, company_id: int, application_id: int) -> Application:
    """The application, but only if it was submitted to one of THIS company's jobs."""
    application = store.get(db, Application, application_id)
    job = store.get(db, Job, application.job_id) if application else None
    if application is None or job is None or job.company_id != company_id:
        raise NotFoundError("Application not found")
    return application


def set_application_status(db: Database, company_id: int, application_id: int, status: ApplicationStatus) -> tuple[Application, bool]:
    application = get_owned_application(db, company_id, application_id)
    previous = application.status
    store.update(db, application, status=status)
    if previous != application.status:
        # The notification worker tells the student. (The company's own request does not wait for it.)
        job = store.get(db, Job, application.job_id)
        company = store.get(db, Company, company_id)
        _announce(topics.APPLICATION_STATUS_CHANGED, application.id, {
            "application_id": application.id, "student_id": application.student_id, "job_id": application.job_id,
            "job_title": job.title if job else "a job", "company_name": company.name if company else "the company",
            "previous_status": previous.value, "status": application.status.value,
        })
    attach_students(db, [application])
    return application, storage.resume_exists(db, application.resume_path)


def get_resume_pdf(db: Database, company_id: int, application_id: int) -> bytes:
    application = get_owned_application(db, company_id, application_id)
    pdf = storage.read_resume(db, application.resume_path)
    if pdf is None:
        raise NotFoundError("Resume file not found")
    return pdf


# ---------- students ----------

def search_students(db: Database, q: str | None = None, major: str | None = None, skill: str | None = None) -> list[Student]:
    """The student directory as a company sees it: filter by name or college, major, or a skill (partial matches)."""
    query: dict = {}
    if q:
        query["$or"] = [{"name": store.contains(q)}, {"college_name": store.contains(q)}]
    if major:
        query["major"] = store.contains(major)
    if skill:
        query["skills"] = store.contains(skill)
    return store.find(db, Student, query, sort=[("name", 1), ("_id", 1)])


def get_student_for_company(db: Database, company_id: int, student_id: int) -> tuple[Student, bool]:
    """A student, plus whether this company may see their contact details: only if the
    student applied to one of its jobs or registered for one of its events."""
    student = store.get(db, Student, student_id)
    if student is None:
        raise NotFoundError("Student not found")
    job_ids = [raw["_id"] for raw in db.jobs.find({"company_id": company_id}, {"_id": 1})]
    event_ids = [raw["_id"] for raw in db.events.find({"company_id": company_id}, {"_id": 1})]
    contact_visible = (
        store.exists(db, Application, {"student_id": student_id, "job_id": {"$in": job_ids}})
        or store.exists(db, Registration, {"student_id": student_id, "event_id": {"$in": event_ids}})
    )
    return student, contact_visible


# ---------- events ----------

def create_event(db: Database, company: Company, data: EventCreate) -> Event:
    """Create an event as this company. A blank eligibility is stored as "All majors", so the registration check
    only has to look for an explicit major.
    """
    return store.insert(
        db, Event,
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


def list_events_with_counts(db: Database, company_id: int) -> list[tuple[Event, int]]:
    events = store.find(db, Event, {"company_id": company_id}, sort=[("date", 1), ("_id", 1)])
    counts = count_by(db, Registration.collection, "event_id", [e.id for e in events])
    return [(event, counts[event.id]) for event in events]


def list_event_registrations(db: Database, company_id: int, event_id: int) -> list[Registration]:
    event = store.get(db, Event, event_id)
    if event is None or event.company_id != company_id:
        raise NotFoundError("Event not found")
    registrations = store.find(db, Registration, {"event_id": event_id}, sort=[("registered_at", -1), ("_id", -1)])
    return attach_students(db, registrations)
