"""
Company-side endpoints.

Every route requires a logged-in company (get_current_company). Resources
owned by another company are reported as 404, not 403, so a company can't
probe which ids exist.

Built in steps -- this file currently covers:
  Step 1: company profile (view/update, profile picture)
  Step 2: job postings (create, list own with applicant counts)
  Step 3: applicants (list, status update, resume preview, student profile)
  Step 4: students tab (search)
  Step 5: events (create, list own, registrants)
"""
import os
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from auth import get_current_company
from db import get_db
from models import Company, Job, Application, ApplicationStatus, Student, Event, Registration
from schemas import (
    CompanyProfileOut, CompanyProfileUpdate, JobCreate, CompanyJobOut,
    ApplicantOut, ApplicationStatusUpdate, StudentWithSkillsOut, CompanyStudentView,
    EventCreate, CompanyEventOut, EventRegistrantOut,
)
from routers.student_routes import (
    PICTURE_DIR, PICTURE_URL_PREFIX, MAX_PICTURE_BYTES, PNG_SIGNATURE, JPEG_SIGNATURE,
    RESUME_DIR, _like,
)

router = APIRouter(prefix="/companies/me", tags=["company"])

# Columns that are NOT NULL in the database -- an explicit null from the
# client must be rejected rather than reaching the DB as a 500.
REQUIRED_PROFILE_FIELDS = {"name", "email"}


# ---------- Step 1: Profile ----------

@router.get("/profile", response_model=CompanyProfileOut)
def get_profile(company: Company = Depends(get_current_company)):
    return company


@router.put("/profile", response_model=CompanyProfileOut)
def update_profile(
    payload: CompanyProfileUpdate,
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if value is None and field in REQUIRED_PROFILE_FIELDS:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{field} cannot be empty")
        setattr(company, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email already registered")
    db.refresh(company)
    return company


@router.post("/profile-picture", response_model=CompanyProfileOut)
def upload_profile_picture(
    picture: UploadFile = File(...),
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    # Read one byte past the limit so an oversized file is detected without
    # loading an arbitrarily large upload into memory.
    data = picture.file.read(MAX_PICTURE_BYTES + 1)
    if len(data) > MAX_PICTURE_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Picture must be 2 MB or smaller")

    # Check the file's actual signature; the client-supplied content type
    # can say anything.
    if data.startswith(PNG_SIGNATURE):
        ext = "png"
    elif data.startswith(JPEG_SIGNATURE):
        ext = "jpg"
    else:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Picture must be a PNG or JPEG image")

    # "company_" prefix keeps company files distinguishable from student
    # pictures (which are named "<student_id>_<random>") in the shared folder.
    file_prefix = f"company_{company.id}_"
    filename = f"{file_prefix}{uuid.uuid4().hex[:8]}.{ext}"
    dest_path = os.path.join(PICTURE_DIR, filename)
    with open(dest_path, "wb") as f:
        f.write(data)

    old_picture = company.profile_picture
    company.profile_picture = f"{PICTURE_URL_PREFIX}{filename}"
    try:
        db.commit()
    except Exception:
        db.rollback()
        os.remove(dest_path)
        raise
    db.refresh(company)

    # Remove the previous picture, but only if it's one of THIS company's own
    # files -- never delete a file that merely sits in the same folder.
    if old_picture and old_picture.startswith(PICTURE_URL_PREFIX):
        old_name = os.path.basename(old_picture)
        if old_name.startswith(file_prefix):
            try:
                os.remove(os.path.join(PICTURE_DIR, old_name))
            except FileNotFoundError:
                pass

    return company


# ---------- Step 2: Job postings ----------

def _company_job_out(job: Job, applicant_count: int) -> dict:
    return {
        "id": job.id,
        "title": job.title,
        "category": job.category.value,
        "posting_date": job.posting_date,
        "deadline": job.deadline,
        "location": job.location,
        "salary": job.salary,
        "description": job.description,
        "applicant_count": applicant_count,
    }


@router.post("/jobs", response_model=CompanyJobOut, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    job = Job(
        company_id=company.id,
        title=payload.title,
        category=payload.category,
        posting_date=payload.posting_date or date.today(),
        deadline=payload.deadline,
        location=payload.location,
        salary=payload.salary,
        description=payload.description,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return _company_job_out(job, 0)


@router.get("/jobs", response_model=list[CompanyJobOut])
def list_my_jobs(
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Job, func.count(Application.id))
        .outerjoin(Application, Application.job_id == Job.id)
        .filter(Job.company_id == company.id)
        .group_by(Job.id)
        .order_by(Job.posting_date.desc(), Job.id.desc())
        .all()
    )
    return [_company_job_out(job, count) for job, count in rows]


# ---------- Step 3: Applicants ----------

def _owned_job(db: Session, company: Company, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if not job or job.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    return job


def _owned_application(db: Session, company: Company, application_id: int) -> Application:
    """The application, but only if it was submitted to one of THIS company's jobs."""
    application = (
        db.query(Application)
        .join(Job, Application.job_id == Job.id)
        .filter(Application.id == application_id, Job.company_id == company.id)
        .first()
    )
    if not application:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return application


def _resume_file(resume_path: str | None) -> str | None:
    """Absolute path of the resume if it is a real file directly inside
    RESUME_DIR, else None. Only the file NAME is used, and the resolved path
    must sit in RESUME_DIR itself, so no stored value can point elsewhere."""
    name = os.path.basename(resume_path or "")
    if not name:
        return None
    base = os.path.realpath(RESUME_DIR)
    full = os.path.realpath(os.path.join(base, name))
    if os.path.dirname(full) != base:
        return None
    return full if os.path.isfile(full) else None


def _applicant_out(application: Application) -> dict:
    return {
        "application_id": application.id,
        "status": application.status.value,
        "applied_date": application.applied_date,
        "resume_available": _resume_file(application.resume_path) is not None,
        "student": application.student,
    }


@router.get("/jobs/{job_id}/applications", response_model=list[ApplicantOut])
def list_applicants(
    job_id: int,
    status_filter: ApplicationStatus | None = Query(None, alias="status", description="Pending | Reviewed | Declined"),
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    _owned_job(db, company, job_id)
    query = (
        db.query(Application)
        .options(joinedload(Application.student))
        .filter(Application.job_id == job_id)
    )
    if status_filter:
        query = query.filter(Application.status == status_filter)
    applications = query.order_by(Application.applied_date.desc(), Application.id.desc()).all()
    return [_applicant_out(a) for a in applications]


@router.put("/applications/{application_id}/status", response_model=ApplicantOut)
def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    application = _owned_application(db, company, application_id)
    application.status = payload.status
    db.commit()
    db.refresh(application)
    return _applicant_out(application)


@router.get("/applications/{application_id}/resume")
def preview_resume(
    application_id: int,
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    application = _owned_application(db, company, application_id)
    path = _resume_file(application.resume_path)
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resume file not found")
    # "inline" so the browser previews the PDF instead of downloading it;
    # nosniff so an uploaded file can't be reinterpreted as something else.
    return FileResponse(
        path,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/students/{student_id}", response_model=CompanyStudentView)
def view_student(
    student_id: int,
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Student not found")

    applied = (
        db.query(Application.id)
        .join(Job, Application.job_id == Job.id)
        .filter(Application.student_id == student_id, Job.company_id == company.id)
        .first()
    ) is not None
    registered = (
        db.query(Registration.id)
        .join(Event, Registration.event_id == Event.id)
        .filter(Registration.student_id == student_id, Event.company_id == company.id)
        .first()
    ) is not None
    contact_visible = applied or registered

    view = CompanyStudentView.model_validate(student)  # copies email/phone from the row...
    view.contact_visible = contact_visible
    if not contact_visible:                            # ...so clear them unless allowed
        view.email = None
        view.phone = None
    return view


# ---------- Step 4: Students tab ----------

@router.get("/students", response_model=list[StudentWithSkillsOut])
def search_students(
    q: str | None = Query(None, max_length=100, description="Match against student name or college"),
    major: str | None = Query(None, max_length=100, description="Filter by major (partial match)"),
    skill: str | None = Query(None, max_length=100, description="Filter by skill (partial match on the skills list)"),
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    query = db.query(Student)
    if q:
        like = _like(q)
        query = query.filter(or_(
            Student.name.ilike(like, escape="\\"),
            Student.college_name.ilike(like, escape="\\"),
        ))
    if major:
        query = query.filter(Student.major.ilike(_like(major), escape="\\"))
    if skill:
        query = query.filter(Student.skills.ilike(_like(skill), escape="\\"))
    return query.order_by(Student.name.asc(), Student.id.asc()).all()


# ---------- Step 5: Events ----------

def _company_event_out(event: Event, registration_count: int) -> dict:
    return {
        "id": event.id,
        "name": event.name,
        "description": event.description,
        "date": event.date,
        "time": event.time,
        "location": event.location,
        "eligibility": event.eligibility,
        "registration_count": registration_count,
    }


@router.post("/events", response_model=CompanyEventOut, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    event = Event(
        company_id=company.id,
        name=payload.name,
        description=payload.description,
        date=payload.date,
        time=payload.time,
        location=payload.location,
        # Students are only blocked when a specific major is set, so a blank
        # eligibility is stored as the explicit "All majors".
        eligibility=payload.eligibility or "All majors",
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return _company_event_out(event, 0)


@router.get("/events", response_model=list[CompanyEventOut])
def list_my_events(
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Event, func.count(Registration.id))
        .outerjoin(Registration, Registration.event_id == Event.id)
        .filter(Event.company_id == company.id)
        .group_by(Event.id)
        .order_by(Event.date.asc(), Event.id.asc())
        .all()
    )
    return [_company_event_out(event, count) for event, count in rows]


@router.get("/events/{event_id}/registrations", response_model=list[EventRegistrantOut])
def list_event_registrations(
    event_id: int,
    company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    event = db.get(Event, event_id)
    if not event or event.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found")
    regs = (
        db.query(Registration)
        .options(joinedload(Registration.student))
        .filter(Registration.event_id == event_id)
        .order_by(Registration.registered_at.desc(), Registration.id.desc())
        .all()
    )
    return [
        {"registration_id": r.id, "registered_at": r.registered_at, "student": r.student}
        for r in regs
    ]
