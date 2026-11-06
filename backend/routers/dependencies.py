"""
FastAPI dependencies shared by the routers: who is logged in?

The login is a server-side session (services/session_service.py): the browser holds an
opaque token in an HttpOnly cookie and MongoDB holds {role, user_id, expires_at}.
"""
from fastapi import Depends, Request, Response
from pymongo.database import Database

from core import db as store
from core.config import settings
from core.db import get_db
from core.exceptions import AuthenticationError
from models import Company, Student
from services import session_service


def session_token(request: Request) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.session_cookie_name, token, max_age=settings.session_ttl_seconds, path="/",
        httponly=True, samesite="lax", secure=settings.cookie_secure,
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(settings.session_cookie_name, path="/")


def _current(request: Request, db: Database, role: str, model, label: str):
    session = session_service.lookup(db, session_token(request))
    if session is None or session["role"] != role:
        raise AuthenticationError(f"Not logged in as a {label}")
    user = store.get(db, model, session["user_id"])
    if user is None:
        raise AuthenticationError("Session invalid")
    return user


def get_current_student(request: Request, db: Database = Depends(get_db)) -> Student:
    return _current(request, db, "student", Student, "student")


def get_current_company(request: Request, db: Database = Depends(get_db)) -> Company:
    return _current(request, db, "company", Company, "company")
