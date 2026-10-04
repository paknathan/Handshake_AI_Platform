from datetime import date, time as dtime, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class StudentSignup(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(min_length=8)
    college_name: Optional[str] = None
    date_of_birth: Optional[date] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    degree: Optional[str] = None
    major: Optional[str] = None
    graduation_year: Optional[int] = None


class StudentLogin(BaseModel):
    email: EmailStr
    password: str


class StudentOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    college_name: Optional[str] = None
    city: Optional[str] = None
    major: Optional[str] = None

    class Config:
        from_attributes = True


class CompanySignup(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(min_length=8)
    location: Optional[str] = None
    description: Optional[str] = None
    contact_info: Optional[str] = None


class CompanyLogin(BaseModel):
    email: EmailStr
    password: str


class CompanyOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    location: Optional[str] = None

    class Config:
        from_attributes = True


# ---------- Student profile (view/update) ----------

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


# ---------- Student directory (browse/search other students) ----------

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


# ---------- AI assistant (stub until Part B) ----------

class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class AssistantChatResponse(BaseModel):
    reply: str


# ---------- Jobs ----------

class JobOut(BaseModel):
    """Summary shape for search results."""
    id: int
    title: str
    company_name: str
    location: Optional[str] = None
    category: str
    salary: Optional[Decimal] = None
    deadline: Optional[date] = None

    class Config:
        from_attributes = True


class JobDetailOut(JobOut):
    """Adds the description, posting date, and company contact info the
    doc's job-details view requires."""
    description: Optional[str] = None
    posting_date: Optional[date] = None
    company_description: Optional[str] = None
    company_contact_info: Optional[str] = None


# ---------- Applications ----------

class ApplicationOut(BaseModel):
    id: int
    job_id: int
    job_title: str
    company_name: str
    status: str
    applied_date: datetime
    resume_path: str

    class Config:
        from_attributes = True


# ---------- Events ----------

class EventOut(BaseModel):
    id: int
    name: str
    company_name: str
    date: date
    time: Optional[dtime] = None
    location: Optional[str] = None
    eligibility: Optional[str] = None

    class Config:
        from_attributes = True


class EventDetailOut(EventOut):
    description: Optional[str] = None


class RegistrationOut(BaseModel):
    id: int
    event_id: int
    event_name: str
    date: date
    registered_at: datetime

    class Config:
        from_attributes = True
