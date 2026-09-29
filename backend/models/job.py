import enum
from datetime import date
from sqlalchemy import Column, Integer, String, Text, Date, DateTime, Numeric, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from db import Base


class JobCategory(str, enum.Enum):
    full_time = "full_time"
    part_time = "part_time"
    on_campus = "on_campus"
    internship = "internship"


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    title = Column(String(150), nullable=False)
    posting_date = Column(Date, default=date.today)
    deadline = Column(Date)
    location = Column(String(120))
    salary = Column(Numeric(10, 2))
    description = Column(Text)
    category = Column(Enum(JobCategory), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    company = relationship("Company", back_populates="jobs")
    applications = relationship("Application", back_populates="job")
