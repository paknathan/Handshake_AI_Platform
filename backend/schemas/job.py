"""Jobs: what students see, and what companies post and list."""
from datetime import date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator
from models import JobCategory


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

    @classmethod
    def from_job(cls, job):
        return cls(id=job.id, title=job.title, company_name=job.company.name, location=job.location,
                   category=job.category.value, salary=job.salary, deadline=job.deadline)


class JobDetailOut(JobOut):
    """Adds the description, posting date, and company contact info the
    doc's job-details view requires."""
    description: Optional[str] = None
    posting_date: Optional[date] = None
    company_description: Optional[str] = None
    company_contact_info: Optional[str] = None
    company_location: Optional[str] = None

    @classmethod
    def from_job(cls, job):
        return cls(id=job.id, title=job.title, company_name=job.company.name, location=job.location,
                   category=job.category.value, salary=job.salary, deadline=job.deadline,
                   description=job.description, posting_date=job.posting_date, company_location=job.company.location,
                   company_description=job.company.description, company_contact_info=job.company.contact_info)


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

    @classmethod
    def from_job(cls, job, applicant_count: int):
        return cls(id=job.id, title=job.title, category=job.category.value, posting_date=job.posting_date,
                   deadline=job.deadline, location=job.location, salary=job.salary,
                   description=job.description, applicant_count=applicant_count)


class SavedJobOut(BaseModel):
    """The answer to 'save this job': which job was saved."""
    job_id: int
    title: str
    company_name: str

    @classmethod
    def from_job(cls, job):
        return cls(job_id=job.id, title=job.title, company_name=job.company.name)
