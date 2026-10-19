from datetime import date, time as dtime, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StrictBool, field_validator, model_validator

from models import JobCategory, ApplicationStatus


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
    profile_picture: Optional[str] = None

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
    profile_picture: Optional[str] = None

    class Config:
        from_attributes = True


# ---------- Company profile (view/update) ----------

class CompanyProfileOut(BaseModel):
    """Full company profile -- everything the doc's Company profile lists,
    minus the password hash."""
    id: int
    name: str
    email: EmailStr
    location: Optional[str] = None
    description: Optional[str] = None
    contact_info: Optional[str] = None
    profile_picture: Optional[str] = None

    class Config:
        from_attributes = True


class CompanyProfileUpdate(BaseModel):
    """Every field optional -- only fields the client sends are changed.
    name and email are NOT NULL columns; the route rejects explicit nulls."""
    name: Optional[str] = Field(None, min_length=1, max_length=150)
    email: Optional[EmailStr] = None
    location: Optional[str] = Field(None, max_length=120)
    description: Optional[str] = None
    contact_info: Optional[str] = Field(None, max_length=255)


# ---------- Company job postings ----------

class JobCreate(BaseModel):
    """Fields from the doc's job-posting dashboard. title and category are
    required; posting_date defaults to today when omitted."""
    # Strip surrounding whitespace BEFORE the length checks, so a title made
    # only of spaces is rejected instead of being stored as an empty string.
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=150)
    category: JobCategory
    posting_date: Optional[date] = None
    deadline: Optional[date] = None
    location: Optional[str] = Field(None, max_length=120)
    # Column is NUMERIC(10, 2): at most 8 digits before the decimal point.
    salary: Optional[Decimal] = Field(None, ge=0, le=Decimal("99999999.99"), max_digits=10, decimal_places=2)
    description: Optional[str] = None

    @model_validator(mode="after")
    def deadline_not_before_posting(self):
        # posting_date falls back to today in the route, so compare against
        # the same default here.
        posted = self.posting_date or date.today()
        if self.deadline and self.deadline < posted:
            raise ValueError("deadline cannot be before the posting date")
        return self


class CompanyJobOut(BaseModel):
    """A job as its owning company sees it, with the number of applicants."""
    id: int
    title: str
    category: str
    posting_date: Optional[date] = None
    deadline: Optional[date] = None
    location: Optional[str] = None
    salary: Optional[Decimal] = None
    description: Optional[str] = None
    applicant_count: int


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


# ---------- Company: applicants, student view, students search ----------

class ApplicantOut(BaseModel):
    """One application as the owning company sees it."""
    application_id: int
    status: str
    applied_date: datetime
    # False for seeded applications, whose resume_path is a placeholder with
    # no file behind it -- lets the UI disable the preview button.
    resume_available: bool
    student: StudentSummaryOut


class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatus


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


# ---------- Company events ----------

class EventCreate(BaseModel):
    """Fields from the doc's company Events tab."""
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=150)
    description: Optional[str] = None
    date: date
    time: Optional[dtime] = None
    location: Optional[str] = Field(None, max_length=120)
    eligibility: Optional[str] = Field(None, max_length=255)  # a major, or "All majors"

    @model_validator(mode="after")
    def date_not_in_past(self):
        if self.date < date.today():
            raise ValueError("event date cannot be in the past")
        return self


class CompanyEventOut(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    date: date
    time: Optional[dtime] = None
    location: Optional[str] = None
    eligibility: Optional[str] = None
    registration_count: int


class EventRegistrantOut(BaseModel):
    registration_id: int
    registered_at: datetime
    student: StudentSummaryOut


# ---------- Student preferences ----------

MAX_PREF_ITEMS = 10      # per list
MAX_PREF_ITEM_LEN = 80   # per item


def _clean_text_list(values):
    """Trim each item, drop blanks, remove case-insensitive duplicates (keeping
    the first spelling and the original order), and enforce the size limits."""
    out, seen = [], set()
    for raw in values:
        item = raw.strip()
        if not item:
            continue
        if len(item) > MAX_PREF_ITEM_LEN:
            raise ValueError(f"each item must be at most {MAX_PREF_ITEM_LEN} characters")
        key = item.casefold()
        if key not in seen:
            seen.add(key)
            out.append(item)
    if len(out) > MAX_PREF_ITEMS:
        raise ValueError(f"at most {MAX_PREF_ITEMS} items allowed")
    return out


class PreferencesIn(BaseModel):
    """A student's complete set of preferences. PUT replaces everything, so any
    field left out is reset to empty. An empty list / null means "no preference"."""
    job_categories: list[JobCategory] = []
    job_cities: list[str] = []
    job_keywords: list[str] = []
    # Column is NUMERIC(10, 2): at most 8 digits before the decimal point.
    min_salary: Optional[Decimal] = Field(None, ge=0, le=Decimal("99999999.99"), max_digits=10, decimal_places=2)
    remote_ok: Optional[StrictBool] = None   # true / false / null (= no preference)
    event_cities: list[str] = []
    event_keywords: list[str] = []

    @field_validator("job_categories", "job_cities", "job_keywords", "event_cities", "event_keywords", mode="before")
    @classmethod
    def null_means_empty(cls, v):
        return [] if v is None else v

    @field_validator("job_cities", "job_keywords", "event_cities", "event_keywords")
    @classmethod
    def clean_text_lists(cls, v):
        return _clean_text_list(v)

    @field_validator("job_categories")
    @classmethod
    def dedupe_categories(cls, v):
        return list(dict.fromkeys(v))


class PreferencesOut(BaseModel):
    """What the API returns. has_preferences is false when nothing is saved
    (including when every field is empty), so a caller can say so plainly."""
    has_preferences: bool
    job_categories: list[str]
    job_cities: list[str]
    job_keywords: list[str]
    min_salary: Optional[Decimal] = None
    remote_ok: Optional[bool] = None
    event_cities: list[str]
    event_keywords: list[str]
    updated_at: Optional[datetime] = None
