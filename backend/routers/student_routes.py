"""
Student endpoints (student-svc): my profile and picture, and the student directory.
My applications live in application_routes.py and my event registrations in
student_registration_routes.py, because those belong to other services.

Declare the /me/... routes BEFORE /{student_id}, or "me" would be read as an id.
"""
from fastapi import APIRouter, Depends, File, Query, UploadFile
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_student
from models import Student
from schemas import StudentProfileOut, StudentProfileUpdate, StudentPublicOut, StudentSummaryOut
from services import student_service

router = APIRouter(prefix="/students", tags=["students"])


@router.get("/me/profile", response_model=StudentProfileOut)
def get_profile(student: Student = Depends(get_current_student)):
    return student


@router.put("/me/profile", response_model=StudentProfileOut)
def update_profile(
    payload: StudentProfileUpdate,
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return student_service.update_profile(db, student, payload)


@router.post("/me/profile-picture", response_model=StudentProfileOut)
def upload_profile_picture(
    picture: UploadFile = File(...),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return student_service.set_profile_picture(db, student, picture.file)


@router.get("", response_model=list[StudentSummaryOut])
def browse_students(
    q: str | None = Query(None, max_length=100, description="Match against student name or college"),
    major: str | None = Query(None, max_length=100, description="Filter by major (partial match)"),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return student_service.search_students(db, q, major)


@router.get("/{student_id}", response_model=StudentPublicOut)
def get_student_public_profile(
    student_id: int,
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return student_service.get_student(db, student_id)
