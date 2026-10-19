"""
Signup / login / logout for both personas, using a signed-cookie session
(SessionMiddleware, configured in main.py). The cookie holds who is logged in:
    {"user_id": <int>, "role": "student" | "company"}
"""
from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from db import get_db
from schemas import CompanyLogin, CompanyOut, CompanySignup, StudentLogin, StudentOut, StudentSignup
from services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _start_session(request: Request, role: str, user) -> None:
    request.session["user_id"] = user.id
    request.session["role"] = role


@router.post("/student/signup", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def student_signup(payload: StudentSignup, request: Request, db: Session = Depends(get_db)):
    student = auth_service.register_student(db, payload)
    _start_session(request, "student", student)
    return student


@router.post("/student/login", response_model=StudentOut)
def student_login(payload: StudentLogin, request: Request, db: Session = Depends(get_db)):
    student = auth_service.authenticate_student(db, payload.email, payload.password)
    _start_session(request, "student", student)
    return student


@router.post("/company/signup", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
def company_signup(payload: CompanySignup, request: Request, db: Session = Depends(get_db)):
    company = auth_service.register_company(db, payload)
    _start_session(request, "company", company)
    return company


@router.post("/company/login", response_model=CompanyOut)
def company_login(payload: CompanyLogin, request: Request, db: Session = Depends(get_db)):
    company = auth_service.authenticate_company(db, payload.email, payload.password)
    _start_session(request, "company", company)
    return company


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out"}


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    role = request.session.get("role")
    user = auth_service.get_session_user(db, role, request.session.get("user_id"))
    schema = StudentOut if role == "student" else CompanyOut
    return {"role": role, "user": schema.model_validate(user)}
