"""Company profile (view/update)."""
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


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
