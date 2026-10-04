"""
Student-side endpoints: profile view/update, job search + details, apply
with resume upload, application tracking, event browsing + registration.

Every route here requires a logged-in student (get_current_student), except
job search/details and event browsing, which are read-only and open to any
authenticated student -- also gated behind login since the doc's feature
list places them under "Student features".
"""
import os
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth import get_current_student
from db import get_db
from models import Student, Job, JobCategory, Company, Application, ApplicationStatus, Event, Registration
from schemas import (
    StudentProfileOut, StudentProfileUpdate,
    StudentSummaryOut, StudentPublicOut,
    JobOut, JobDetailOut,
    ApplicationOut,
    EventOut, EventDetailOut, RegistrationOut,
)

router = APIRouter(tags=["student"])

RESUME_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads", "resumes")
os.makedirs(RESUME_DIR, exist_ok=True)

# Profile pictures live in their own folder so main.py can serve ONLY this
# folder as static files. Resumes (above) must never be served that way.
PICTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads", "profile_pictures")
PICTURE_URL_PREFIX = "uploads/profile_pictures/"
os.makedirs(PICTURE_DIR, exist_ok=True)
MAX_PICTURE_BYTES = 2 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"

# Columns that are NOT NULL in the database -- an explicit null from the
# client must be rejected rather than reaching the DB as a 500.
REQUIRED_PROFILE_FIELDS = {"name", "email"}


def _like(term: str) -> str:
    """Wrap a search term for LIKE, escaping % and _ so users can't inject wildcards."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# ---------- Profile ----------

@router.get("/students/me/profile", response_model=StudentProfileOut)
def get_profile(student: Student = Depends(get_current_student)):
    return student


@router.put("/students/me/profile", response_model=StudentProfileOut)
def update_profile(
    payload: StudentProfileUpdate,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if value is None and field in REQUIRED_PROFILE_FIELDS:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{field} cannot be empty")
        setattr(student, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email already registered")
    db.refresh(student)
    return student


@router.post("/students/me/profile-picture", response_model=StudentProfileOut)
def upload_profile_picture(
    picture: UploadFile = File(...),
    student: Student = Depends(get_current_student),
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

    filename = f"{student.id}_{uuid.uuid4().hex[:8]}.{ext}"
    dest_path = os.path.join(PICTURE_DIR, filename)
    with open(dest_path, "wb") as f:
        f.write(data)

    old_picture = student.profile_picture
    student.profile_picture = f"{PICTURE_URL_PREFIX}{filename}"
    try:
        db.commit()
    except Exception:
        db.rollback()
        os.remove(dest_path)
        raise
    db.refresh(student)

    # Remove the previous picture (only if it's one of ours) so files don't pile up.
    if old_picture and old_picture.startswith(PICTURE_URL_PREFIX):
        try:
            os.remove(os.path.join(PICTURE_DIR, os.path.basename(old_picture)))
        except FileNotFoundError:
            pass

    return student


# ---------- Browse / search other students ----------

@router.get("/students", response_model=list[StudentSummaryOut])
def browse_students(
    q: str | None = Query(None, max_length=100, description="Match against student name or college"),
    major: str | None = Query(None, max_length=100, description="Filter by major (partial match)"),
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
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
    return query.order_by(Student.name.asc()).all()


@router.get("/students/{student_id}", response_model=StudentPublicOut)
def get_student_public_profile(
    student_id: int,
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    other = db.get(Student, student_id)
    if not other:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Student not found")
    return other


# ---------- Job search / details ----------

def _job_to_out(job: Job) -> dict:
    return {
        "id": job.id,
        "title": job.title,
        "company_name": job.company.name,
        "location": job.location,
        "category": job.category.value,
        "salary": job.salary,
        "deadline": job.deadline,
    }


@router.get("/jobs", response_model=list[JobOut])
def search_jobs(
    q: str | None = Query(None, description="Match against job title or company name"),
    category: JobCategory | None = Query(None, description="full_time | part_time | on_campus | internship"),
    city: str | None = Query(None, description="Filter by job location"),
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    query = db.query(Job).join(Company)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Job.title.ilike(like), Company.name.ilike(like)))
    if category:
        query = query.filter(Job.category == category)
    if city:
        query = query.filter(Job.location.ilike(f"%{city}%"))
    jobs = query.order_by(Job.posting_date.desc()).all()
    return [_job_to_out(j) for j in jobs]


@router.get("/jobs/{job_id}", response_model=JobDetailOut)
def get_job_details(
    job_id: int,
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    return {
        **_job_to_out(job),
        "description": job.description,
        "posting_date": job.posting_date,
        "company_description": job.company.description,
        "company_contact_info": job.company.contact_info,
    }


# ---------- Apply with resume upload ----------

@router.post("/jobs/{job_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def apply_to_job(
    job_id: int,
    resume: UploadFile = File(...),
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")

    if job.deadline and job.deadline < date.today():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Application deadline has passed")

    already_applied = (
        db.query(Application)
        .filter(Application.student_id == student.id, Application.job_id == job_id)
        .first()
    )
    if already_applied:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You already applied to this job")

    if resume.content_type != "application/pdf":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Resume must be a PDF file")

    filename = f"{student.id}_{job_id}_{uuid.uuid4().hex[:8]}.pdf"
    dest_path = os.path.join(RESUME_DIR, filename)
    with open(dest_path, "wb") as f:
        f.write(resume.file.read())

    application = Application(
        student_id=student.id,
        job_id=job_id,
        resume_path=f"uploads/resumes/{filename}",
        status=ApplicationStatus.Pending,
    )
    db.add(application)
    db.commit()
    db.refresh(application)

    return {
        "id": application.id,
        "job_id": job.id,
        "job_title": job.title,
        "company_name": job.company.name,
        "status": application.status.value,
        "applied_date": application.applied_date,
        "resume_path": application.resume_path,
    }


# ---------- Application tracking ----------

@router.get("/students/me/applications", response_model=list[ApplicationOut])
def list_my_applications(
    status_filter: str | None = Query(None, alias="status", description="Pending | Reviewed | Declined"),
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    query = db.query(Application).filter(Application.student_id == student.id)
    if status_filter:
        query = query.filter(Application.status == status_filter)
    applications = query.order_by(Application.applied_date.desc()).all()
    return [
        {
            "id": a.id,
            "job_id": a.job_id,
            "job_title": a.job.title,
            "company_name": a.job.company.name,
            "status": a.status.value,
            "applied_date": a.applied_date,
            "resume_path": a.resume_path,
        }
        for a in applications
    ]


# ---------- Events: browse + register ----------

@router.get("/events", response_model=list[EventOut])
def search_events(
    q: str | None = Query(None, description="Match against event name"),
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    query = db.query(Event).join(Company).filter(Event.date >= date.today())
    if q:
        query = query.filter(Event.name.ilike(f"%{q}%"))
    events = query.order_by(Event.date.asc()).all()
    return [
        {
            "id": e.id,
            "name": e.name,
            "company_name": e.company.name,
            "date": e.date,
            "time": e.time,
            "location": e.location,
            "eligibility": e.eligibility,
        }
        for e in events
    ]


@router.get("/events/{event_id}", response_model=EventDetailOut)
def get_event_details(
    event_id: int,
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found")
    return {
        "id": event.id,
        "name": event.name,
        "company_name": event.company.name,
        "date": event.date,
        "time": event.time,
        "location": event.location,
        "eligibility": event.eligibility,
        "description": event.description,
    }


@router.post("/events/{event_id}/register", response_model=RegistrationOut, status_code=status.HTTP_201_CREATED)
def register_for_event(
    event_id: int,
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found")

    if event.eligibility and event.eligibility != "All majors" and event.eligibility != student.major:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Not eligible -- this event requires major '{event.eligibility}'",
        )

    already_registered = (
        db.query(Registration)
        .filter(Registration.student_id == student.id, Registration.event_id == event_id)
        .first()
    )
    if already_registered:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Already registered for this event")

    registration = Registration(student_id=student.id, event_id=event_id)
    db.add(registration)
    db.commit()
    db.refresh(registration)

    return {
        "id": registration.id,
        "event_id": event.id,
        "event_name": event.name,
        "date": event.date,
        "registered_at": registration.registered_at,
    }


@router.get("/students/me/registrations", response_model=list[RegistrationOut])
def list_my_registrations(
    db: Session = Depends(get_db),
    student: Student = Depends(get_current_student),
):
    regs = (
        db.query(Registration)
        .filter(Registration.student_id == student.id)
        .order_by(Registration.registered_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "event_id": r.event_id,
            "event_name": r.event.name,
            "date": r.event.date,
            "registered_at": r.registered_at,
        }
        for r in regs
    ]
