"""A company's applicants: list, change status, preview the resume (application-svc)."""
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_company
from models import ApplicationStatus, Company
from schemas import ApplicantOut, ApplicationStatusUpdate
from services import company_service

router = APIRouter(prefix="/companies/me", tags=["company"])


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
