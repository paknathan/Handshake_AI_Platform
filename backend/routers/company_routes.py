"""
Company-only endpoints. Every route requires a logged-in company, and anything
owned by another company is reported as 404, not 403, so a company can't probe
which ids exist. All the rules live in services/company_service.py.
"""
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import Response
from pymongo.database import Database

from db import get_db
from dependencies import get_current_company
from models import ApplicationStatus, Company
from schemas import (
    ApplicantOut, ApplicationStatusUpdate, CompanyEventOut, CompanyJobOut, CompanyProfileOut, CompanyProfileUpdate,
    CompanyStudentView, EventCreate, EventRegistrantOut, JobCreate, StudentWithSkillsOut,
)
from services import company_service

router = APIRouter(prefix="/companies/me", tags=["company"])


# ---------- profile ----------

@router.get("/profile", response_model=CompanyProfileOut)
def get_profile(company: Company = Depends(get_current_company)):
    return company


@router.put("/profile", response_model=CompanyProfileOut)
def update_profile(payload: CompanyProfileUpdate, company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return company_service.update_profile(db, company, payload)


@router.post("/profile-picture", response_model=CompanyProfileOut)
def upload_profile_picture(picture: UploadFile = File(...), company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return company_service.set_logo(db, company, picture.file)


# ---------- jobs ----------

@router.post("/jobs", response_model=CompanyJobOut, status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return CompanyJobOut.from_job(company_service.create_job(db, company, payload), 0)


@router.get("/jobs", response_model=list[CompanyJobOut])
def list_my_jobs(company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return [CompanyJobOut.from_job(job, count) for job, count in company_service.list_jobs_with_counts(db, company.id)]


# ---------- applicants ----------

@router.get("/jobs/{job_id}/applications", response_model=list[ApplicantOut])
def list_applicants(
    job_id: int,
    status_filter: ApplicationStatus | None = Query(None, alias="status", description="Pending | Reviewed | Declined"),
    company: Company = Depends(get_current_company),
    db: Database = Depends(get_db),
):
    rows = company_service.list_applicants(db, company.id, job_id, status_filter)
    return [ApplicantOut.from_application(application, available) for application, available in rows]


@router.put("/applications/{application_id}/status", response_model=ApplicantOut)
def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    company: Company = Depends(get_current_company),
    db: Database = Depends(get_db),
):
    application, available = company_service.set_application_status(db, company.id, application_id, payload.status)
    return ApplicantOut.from_application(application, available)


@router.get("/applications/{application_id}/resume")
def preview_resume(application_id: int, company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    pdf = company_service.get_resume_pdf(db, company.id, application_id)
    # "inline" so the browser previews the PDF instead of downloading it;
    # nosniff so an uploaded file can't be reinterpreted as something else.
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline", "X-Content-Type-Options": "nosniff"},
    )


# ---------- students ----------

@router.get("/students", response_model=list[StudentWithSkillsOut])
def search_students(
    q: str | None = Query(None, max_length=100, description="Match against student name or college"),
    major: str | None = Query(None, max_length=100, description="Filter by major (partial match)"),
    skill: str | None = Query(None, max_length=100, description="Filter by skill (partial match on the skills list)"),
    company: Company = Depends(get_current_company),
    db: Database = Depends(get_db),
):
    return company_service.search_students(db, q, major, skill)


@router.get("/students/{student_id}", response_model=CompanyStudentView)
def view_student(student_id: int, company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    student, contact_visible = company_service.get_student_for_company(db, company.id, student_id)
    return CompanyStudentView.from_student(student, contact_visible)


# ---------- events ----------

@router.post("/events", response_model=CompanyEventOut, status_code=status.HTTP_201_CREATED)
def create_event(payload: EventCreate, company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return CompanyEventOut.from_event(company_service.create_event(db, company, payload), 0)


@router.get("/events", response_model=list[CompanyEventOut])
def list_my_events(company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return [CompanyEventOut.from_event(event, count) for event, count in company_service.list_events_with_counts(db, company.id)]


@router.get("/events/{event_id}/registrations", response_model=list[EventRegistrantOut])
def list_event_registrations(event_id: int, company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return [EventRegistrantOut.from_registration(r) for r in company_service.list_event_registrations(db, company.id, event_id)]
