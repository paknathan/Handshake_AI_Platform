"""
Student-only endpoints: my profile and picture, my applications and event
registrations, and the student directory. (Jobs and events have their own routers.)

Declare the /me/... routes BEFORE /{student_id}, or "me" would be read as an id.
"""
from fastapi import APIRouter, Depends, File, Query, UploadFile
from pymongo.database import Database

from db import get_db
from dependencies import get_current_student
from models import ApplicationStatus, Student
from schemas import (
    ApplicationOut, RegistrationOut, StudentProfileOut, StudentProfileUpdate, StudentPublicOut, StudentSummaryOut,
)
from services import application_service, event_service, student_service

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


@router.get("/me/applications", response_model=list[ApplicationOut])
def list_my_applications(
    status_filter: ApplicationStatus | None = Query(None, alias="status", description="Pending | Reviewed | Declined"),
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    applications = application_service.list_student_applications(db, student.id, status_filter)
    return [ApplicationOut.from_application(a) for a in applications]


@router.get("/me/registrations", response_model=list[RegistrationOut])
def list_my_registrations(
    student: Student = Depends(get_current_student),
    db: Database = Depends(get_db),
):
    return [RegistrationOut.from_registration(r) for r in event_service.list_student_registrations(db, student.id)]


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
