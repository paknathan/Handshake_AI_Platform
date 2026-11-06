"""A company's job postings (job-svc)."""
from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_company
from models import Company
from schemas import CompanyJobOut, JobCreate
from services import company_service

router = APIRouter(prefix="/companies/me", tags=["company"])


# ---------- jobs ----------

@router.post("/jobs", response_model=CompanyJobOut, status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return CompanyJobOut.from_job(company_service.create_job(db, company, payload), 0)


@router.get("/jobs", response_model=list[CompanyJobOut])
def list_my_jobs(company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return [CompanyJobOut.from_job(job, count) for job, count in company_service.list_jobs_with_counts(db, company.id)]
