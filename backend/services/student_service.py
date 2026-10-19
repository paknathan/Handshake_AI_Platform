"""Student profile and the student directory."""
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from exceptions import NotFoundError
from models import Student
from schemas import StudentProfileUpdate
from services import storage
from services.profiles import apply_profile_updates
from utils.text import like_pattern

REQUIRED_PROFILE_FIELDS = {"name", "email"}  # NOT NULL columns


def update_profile(db: Session, student: Student, data: StudentProfileUpdate) -> Student:
    return apply_profile_updates(db, student, data.model_dump(exclude_unset=True), REQUIRED_PROFILE_FIELDS)


def set_profile_picture(db: Session, student: Student, file_obj) -> Student:
    prefix = f"{student.id}_"
    new_url = storage.save_picture(file_obj, prefix)
    old_url = student.profile_picture
    student.profile_picture = new_url
    try:
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_picture(new_url, prefix)  # don't leave an orphan file behind
        raise
    db.refresh(student)
    storage.delete_picture(old_url, prefix)  # only after the new one is safely saved
    return student


def search_students(db: Session, q: str | None = None, major: str | None = None) -> list[Student]:
    stmt = select(Student)
    if q:
        like = like_pattern(q)
        stmt = stmt.where(or_(Student.name.ilike(like, escape="\\"), Student.college_name.ilike(like, escape="\\")))
    if major:
        stmt = stmt.where(Student.major.ilike(like_pattern(major), escape="\\"))
    return list(db.scalars(stmt.order_by(Student.name.asc(), Student.id.asc())))


def get_student(db: Session, student_id: int) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise NotFoundError("Student not found")
    return student
