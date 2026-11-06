"""
Company profile and the student directory, as a company sees it (company-svc). Every route requires a
logged-in company, and anything owned by another company is reported as 404, not 403, so a company can't
probe which ids exist. The company's jobs, applicants and events are in company_job_routes.py,
company_applicant_routes.py and company_event_routes.py, because those belong to other services.
All the rules live in services/company_service.py.
"""
from fastapi import APIRouter, Depends, File, Query, UploadFile
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_company
from models import Company
from schemas import CompanyProfileOut, CompanyProfileUpdate, CompanyStudentView, StudentWithSkillsOut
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
