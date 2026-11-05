"""Student profile and the student directory."""
from pymongo.database import Database

from core import db as store
from core.exceptions import NotFoundError
from models import Student
from schemas import StudentProfileUpdate
from services import storage
from services.profiles import apply_profile_updates

REQUIRED_PROFILE_FIELDS = {"name", "email"}


def update_profile(db: Database, student: Student, data: StudentProfileUpdate) -> Student:
    return apply_profile_updates(db, student, data.model_dump(exclude_unset=True), REQUIRED_PROFILE_FIELDS)


def set_profile_picture(db: Database, student: Student, file_obj) -> Student:
    """Replace a student's picture. Store the new file first, then switch the profile to it, and only then delete
    the old one, so a failure at any step never leaves the student without a picture or with a dangling reference.
    """
    prefix = f"{student.id}_"
    new_url = storage.save_picture(db, file_obj, prefix)
    old_url = student.profile_picture
    try:
        store.update(db, student, profile_picture=new_url)
    except Exception:
        storage.delete_picture(db, new_url, prefix)  # don't leave an orphan file behind
        raise
    storage.delete_picture(db, old_url, prefix)  # only after the new one is safely saved
    return student


def search_students(db: Database, q: str | None = None, major: str | None = None) -> list[Student]:
    query: dict = {}
    if q:
        query["$or"] = [{"name": store.contains(q)}, {"college_name": store.contains(q)}]
    if major:
        query["major"] = store.contains(major)
    return store.find(db, Student, query, sort=[("name", 1), ("_id", 1)])


def get_student(db: Database, student_id: int) -> Student:
    student = store.get(db, Student, student_id)
    if student is None:
        raise NotFoundError("Student not found")
    return student
