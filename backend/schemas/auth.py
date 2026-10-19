"""Signup / login request bodies and the small user summaries returned by the auth routes."""
from datetime import date
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator
from .common import _check_email_length, _check_password, _text


class StudentSignup(BaseModel):
    name: _text(120, min_length=1)
    email: EmailStr
    password: str = Field(min_length=8)
    college_name: Optional[_text(150)] = None
    date_of_birth: Optional[date] = None
    city: Optional[_text(80)] = None
    state: Optional[_text(80)] = None
    country: Optional[_text(80)] = None
    degree: Optional[_text(100)] = None
    major: Optional[_text(100)] = None
    graduation_year: Optional[int] = Field(None, ge=1950, le=2100)

    _password_ok = field_validator("password")(_check_password)
    _email_ok = field_validator("email")(_check_email_length)

    @field_validator("college_name", "city", "state", "country", "degree", "major")
    @classmethod
    def blank_means_none(cls, v):
        return v or None  # a blank optional field is stored as "not provided"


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
    name: _text(150, min_length=1)
    email: EmailStr
    password: str = Field(min_length=8)
    location: Optional[_text(120)] = None
    description: Optional[_text(5000)] = None
    contact_info: Optional[_text(255)] = None

    _password_ok = field_validator("password")(_check_password)
    _email_ok = field_validator("email")(_check_email_length)

    @field_validator("location", "description", "contact_info")
    @classmethod
    def blank_means_none(cls, v):
        return v or None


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
