"""Signup, login and 'who is in this session' for both personas."""
from pymongo.database import Database

from core import db as store
from core.exceptions import AuthenticationError, BadRequestError
from models import Company, Student
from schemas import CompanySignup, StudentSignup
from services.security import hash_password, verify_password


def _create_user(db: Database, cls, **values):
    try:
        return store.insert(db, cls, **values)
    except store.DuplicateKeyError:
        raise BadRequestError("Email already registered")


def register_student(db: Database, data: StudentSignup) -> Student:
    """Create a student account. The password is hashed with bcrypt; a duplicate email is rejected by the unique
    email index (case-insensitive), which also covers two signups racing each other.
    """
    return _create_user(
        db, Student,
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
    )


def register_company(db: Database, data: CompanySignup) -> Company:
    """Create a company account (same rules as register_student)."""
    return _create_user(
        db, Company,
        name=data.name,
        email=data.email,
        hashed_password=hash_password(data.password),
        location=data.location,
        description=data.description,
        contact_info=data.contact_info,
    )


def _authenticate(db: Database, model, email: str, password: str):
    user = store.find_one(db, model, {"email": email})
    # Same message for "no such user" and "wrong password" so it can't be used to find accounts.
    if user is None or not verify_password(password, user.hashed_password):
        raise AuthenticationError("Invalid email or password")
    return user


def authenticate_student(db: Database, email: str, password: str) -> Student:
    return _authenticate(db, Student, email, password)


def authenticate_company(db: Database, email: str, password: str) -> Company:
    return _authenticate(db, Company, email, password)


def get_session_user(db: Database, role: str | None, user_id: int | None):
    """The student or company a session points at, or AuthenticationError."""
    if not role or not user_id:
        raise AuthenticationError("Not logged in")
    model = {"student": Student, "company": Company}.get(role)
    user = store.get(db, model, user_id) if model else None
    if user is None:
        raise AuthenticationError("Session invalid")
    return user
