"""Signup, login and 'who is in this session' for both personas."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from exceptions import AuthenticationError, BadRequestError
from models import Company, Student
from schemas import CompanySignup, StudentSignup
from services.security import hash_password, verify_password


def _save_new_user(db: Session, user):
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise BadRequestError("Email already registered")
    db.refresh(user)
    return user


def register_student(db: Session, data: StudentSignup) -> Student:
    return _save_new_user(db, Student(
        name=data.name,
        email=data.email,
        hashed_password=hash_password(data.password),
        college_name=data.college_name,
        date_of_birth=data.date_of_birth,
        city=data.city,
        state=data.state,
        country=data.country,
        degree=data.degree,
        major=data.major,
        graduation_year=data.graduation_year,
    ))


def register_company(db: Session, data: CompanySignup) -> Company:
    return _save_new_user(db, Company(
        name=data.name,
        email=data.email,
        hashed_password=hash_password(data.password),
        location=data.location,
        description=data.description,
        contact_info=data.contact_info,
    ))


def _authenticate(db: Session, model, email: str, password: str):
    user = db.scalar(select(model).where(model.email == email))
    # Same message for "no such user" and "wrong password" so it can't be used to find accounts.
    if user is None or not verify_password(password, user.hashed_password):
        raise AuthenticationError("Invalid email or password")
    return user


def authenticate_student(db: Session, email: str, password: str) -> Student:
    return _authenticate(db, Student, email, password)


def authenticate_company(db: Session, email: str, password: str) -> Company:
    return _authenticate(db, Company, email, password)


def get_session_user(db: Session, role: str | None, user_id: int | None):
    """The student or company a session cookie points at, or AuthenticationError."""
    if not role or not user_id:
        raise AuthenticationError("Not logged in")
    model = {"student": Student, "company": Company}.get(role)
    user = db.get(model, user_id) if model else None
    if user is None:
        raise AuthenticationError("Session invalid")
    return user
