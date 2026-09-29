"""
Password hashing and session-based auth dependencies.

Session data shape (stored in the signed cookie via SessionMiddleware,
configured in main.py):
    {"user_id": <int>, "role": "student" | "company"}

get_current_student / get_current_company are FastAPI dependencies for
later endpoints that need to know who's logged in (profile CRUD, job
posting, applications, etc.) -- not used by the auth routes themselves,
which set the session rather than read it.
"""
from fastapi import Request, Depends, HTTPException, status
from passlib.hash import bcrypt
from sqlalchemy.orm import Session

from db import get_db
from models import Student, Company


def hash_password(password: str) -> str:
    return bcrypt.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.verify(password, hashed)


def get_current_student(request: Request, db: Session = Depends(get_db)) -> Student:
    if request.session.get("role") != "student":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in as a student")
    student = db.get(Student, request.session.get("user_id"))
    if not student:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session invalid")
    return student


def get_current_company(request: Request, db: Session = Depends(get_db)) -> Company:
    if request.session.get("role") != "company":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in as a company")
    company = db.get(Company, request.session.get("user_id"))
    if not company:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session invalid")
    return company
