"""
Signup / login / logout endpoints for both student and company personas,
using session-based auth (server-side signed-cookie session via
SessionMiddleware, configured in main.py).
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from db import get_db
from models import Student, Company
from schemas import (
    StudentSignup, StudentLogin, StudentOut,
    CompanySignup, CompanyLogin, CompanyOut,
)
from auth import hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


# ---------- Student ----------

@router.post("/student/signup", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def student_signup(payload: StudentSignup, request: Request, db: Session = Depends(get_db)):
    student = Student(
        name=payload.name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        college_name=payload.college_name,
        date_of_birth=payload.date_of_birth,
        city=payload.city,
        state=payload.state,
        country=payload.country,
        degree=payload.degree,
        major=payload.major,
        graduation_year=payload.graduation_year,
    )
    db.add(student)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email already registered")
    db.refresh(student)

    request.session["user_id"] = student.id
    request.session["role"] = "student"
    return student


@router.post("/student/login", response_model=StudentOut)
def student_login(payload: StudentLogin, request: Request, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.email == payload.email).first()
    if not student or not verify_password(payload.password, student.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")

    request.session["user_id"] = student.id
    request.session["role"] = "student"
    return student


# ---------- Company ----------

@router.post("/company/signup", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
def company_signup(payload: CompanySignup, request: Request, db: Session = Depends(get_db)):
    company = Company(
        name=payload.name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        location=payload.location,
        description=payload.description,
        contact_info=payload.contact_info,
    )
    db.add(company)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email already registered")
    db.refresh(company)

    request.session["user_id"] = company.id
    request.session["role"] = "company"
    return company


@router.post("/company/login", response_model=CompanyOut)
def company_login(payload: CompanyLogin, request: Request, db: Session = Depends(get_db)):
    company = db.query(Company).filter(Company.email == payload.email).first()
    if not company or not verify_password(payload.password, company.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")

    request.session["user_id"] = company.id
    request.session["role"] = "company"
    return company


# ---------- Shared ----------

@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out"}


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    role = request.session.get("role")
    user_id = request.session.get("user_id")
    if not role or not user_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")

    if role == "student":
        student = db.get(Student, user_id)
        if not student:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session invalid")
        return {"role": "student", "user": StudentOut.model_validate(student)}

    company = db.get(Company, user_id)
    if not company:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session invalid")
    return {"role": "company", "user": CompanyOut.model_validate(company)}
