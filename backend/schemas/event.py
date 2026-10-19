"""Events: what students browse and register for, and what companies post and list."""
from datetime import date, datetime, time as dtime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .student import StudentSummaryOut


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

    @classmethod
    def from_event(cls, event):
        return cls(id=event.id, name=event.name, company_name=event.company.name, date=event.date,
                   time=event.time, location=event.location, eligibility=event.eligibility)


class EventDetailOut(EventOut):
    description: Optional[str] = None

    @classmethod
    def from_event(cls, event):
        return cls(id=event.id, name=event.name, company_name=event.company.name, date=event.date,
                   time=event.time, location=event.location, eligibility=event.eligibility,
                   description=event.description)


class RegistrationOut(BaseModel):
    id: int
    event_id: int
    event_name: str
    date: date
    registered_at: datetime

    class Config:
        from_attributes = True

    @classmethod
    def from_registration(cls, registration):
        return cls(id=registration.id, event_id=registration.event_id, event_name=registration.event.name,
                   date=registration.event.date, registered_at=registration.registered_at)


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

    @classmethod
    def from_event(cls, event, registration_count: int):
        return cls(id=event.id, name=event.name, description=event.description, date=event.date,
                   time=event.time, location=event.location, eligibility=event.eligibility,
                   registration_count=registration_count)


class EventRegistrantOut(BaseModel):
    registration_id: int
    registered_at: datetime
    student: StudentSummaryOut

    @classmethod
    def from_registration(cls, registration):
        return cls(registration_id=registration.id, registered_at=registration.registered_at,
                   student=StudentSummaryOut.model_validate(registration.student))
