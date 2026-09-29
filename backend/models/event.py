from sqlalchemy import Column, Integer, String, Text, Date, Time, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from db import Base


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    name = Column(String(150), nullable=False)
    description = Column(Text)
    date = Column(Date, nullable=False)
    time = Column(Time)
    location = Column(String(120))
    eligibility = Column(String(255))  # e.g. required major, or "All majors"
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    company = relationship("Company", back_populates="events")
    registrations = relationship("Registration", back_populates="event")
