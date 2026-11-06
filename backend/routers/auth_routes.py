"""
Signup / login / logout for both personas, using a server-side session
(services/session_service.py): the cookie holds an opaque token and MongoDB holds who is
logged in and when the session expires.
"""
from fastapi import APIRouter, Depends, Request, Response, status
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import clear_session_cookie, session_token, set_session_cookie
from schemas import CompanyLogin, CompanyOut, CompanySignup, StudentLogin, StudentOut, StudentSignup
from services import auth_service, session_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _start_session(response: Response, db: Database, role: str, user) -> None:
    set_session_cookie(response, session_service.create(db, role, user.id))


@router.post("/student/signup", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def student_signup(payload: StudentSignup, response: Response, db: Database = Depends(get_db)):
    student = auth_service.register_student(db, payload)
    _start_session(response, db, "student", student)
    return student


@router.post("/student/login", response_model=StudentOut)
def student_login(payload: StudentLogin, response: Response, db: Database = Depends(get_db)):
    student = auth_service.authenticate_student(db, payload.email, payload.password)
    _start_session(response, db, "student", student)
    return student


@router.post("/company/signup", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
def company_signup(payload: CompanySignup, response: Response, db: Database = Depends(get_db)):
    company = auth_service.register_company(db, payload)
    _start_session(response, db, "company", company)
    return company


@router.post("/company/login", response_model=CompanyOut)
def company_login(payload: CompanyLogin, response: Response, db: Database = Depends(get_db)):
    company = auth_service.authenticate_company(db, payload.email, payload.password)
    _start_session(response, db, "company", company)
    return company


@router.post("/logout")
def logout(request: Request, response: Response, db: Database = Depends(get_db)):
    session_service.destroy(db, session_token(request))
    clear_session_cookie(response)
    return {"message": "Logged out"}


@router.get("/me")
def me(request: Request, db: Database = Depends(get_db)):
    session = session_service.lookup(db, session_token(request)) or {}
    role = session.get("role")
    user = auth_service.get_session_user(db, role, session.get("user_id"))
    schema = StudentOut if role == "student" else CompanyOut
    return {"role": role, "user": schema.model_validate(user)}
