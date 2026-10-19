"""
FastAPI dependencies shared by the routers: who is logged in?

The login lives in a signed session cookie (SessionMiddleware, see main.py):
    {"user_id": <int>, "role": "student" | "company"}
"""
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from db import get_db
from exceptions import AuthenticationError
from models import Company, Student


def get_current_student(request: Request, db: Session = Depends(get_db)) -> Student:
    if request.session.get("role") != "student":
        raise AuthenticationError("Not logged in as a student")
    student = db.get(Student, request.session.get("user_id"))
    if student is None:
        raise AuthenticationError("Session invalid")
    return student


def get_current_company(request: Request, db: Session = Depends(get_db)) -> Company:
    if request.session.get("role") != "company":
        raise AuthenticationError("Not logged in as a company")
    company = db.get(Company, request.session.get("user_id"))
    if company is None:
        raise AuthenticationError("Session invalid")
    return company
