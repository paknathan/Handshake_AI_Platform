"""Student profile, the student directory, and the student view a company sees."""
from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class StudentProfileOut(BaseModel):
    """Full profile -- everything the doc's Profile page lists, minus the
    password hash."""
    id: int
    name: str
    email: EmailStr
    college_name: Optional[str] = None
    date_of_birth: Optional[date] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    career_objective: Optional[str] = None
    degree: Optional[str] = None
    major: Optional[str] = None
    graduation_year: Optional[int] = None
    cgpa: Optional[float] = None
    experience: Optional[str] = None
    skills: Optional[str] = None
    profile_picture: Optional[str] = None
    phone: Optional[str] = None

    class Config:
        from_attributes = True


class StudentProfileUpdate(BaseModel):
    """Every field is optional -- only fields the client actually sends are
    changed (see student_routes.update_profile)."""
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    email: Optional[EmailStr] = None
    date_of_birth: Optional[date] = None
    city: Optional[str] = Field(None, max_length=80)
    state: Optional[str] = Field(None, max_length=80)
    country: Optional[str] = Field(None, max_length=80)
    career_objective: Optional[str] = None
    college_name: Optional[str] = Field(None, max_length=150)
    degree: Optional[str] = Field(None, max_length=100)
    major: Optional[str] = Field(None, max_length=100)
    graduation_year: Optional[int] = Field(None, ge=1950, le=2100)
    cgpa: Optional[float] = Field(None, ge=0, le=4.0)  # assumes a 4.0 scale
    experience: Optional[str] = None
    phone: Optional[str] = Field(None, max_length=20)
    skills: Optional[str] = None  # comma-separated, e.g. "Python, SQL"


class StudentSummaryOut(BaseModel):
    """What one student can see about another in the directory. Deliberately
    excludes email, phone, and date of birth."""
    id: int
    name: str
    college_name: Optional[str] = None
    major: Optional[str] = None
    graduation_year: Optional[int] = None
    city: Optional[str] = None
    profile_picture: Optional[str] = None

    class Config:
        from_attributes = True


class StudentPublicOut(StudentSummaryOut):
    """Adds the profile fields that make sense to show another student."""
    degree: Optional[str] = None
    career_objective: Optional[str] = None
    skills: Optional[str] = None


class StudentWithSkillsOut(StudentSummaryOut):
    """Directory row for the company Students tab: adds skills so the
    skillset search results make sense."""
    skills: Optional[str] = None


class CompanyStudentView(StudentPublicOut):
    """A student profile as a company sees it. email and phone are filled in
    only when the student applied to one of this company's jobs or
    registered for one of its events; otherwise they are null."""
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    contact_visible: bool = False

    @classmethod
    def from_student(cls, student, contact_visible: bool):
        """Build the view; email/phone are only filled in when the company may see them."""
        view = cls.model_validate(student)
        view.contact_visible = contact_visible
        if not contact_visible:
            view.email = None
            view.phone = None
        return view


class NotificationOut(BaseModel):
    """One message for the logged-in student (made by the notification worker)."""
    id: int
    kind: str
    message: str
    application_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True
