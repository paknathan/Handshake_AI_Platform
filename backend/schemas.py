from datetime import date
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
