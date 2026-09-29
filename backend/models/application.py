import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from db import Base


class ApplicationStatus(str, enum.Enum):
    Pending = "Pending"
    Reviewed = "Reviewed"
    Declined = "Declined"


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    resume_path = Column(String(255), nullable=False)
    status = Column(Enum(ApplicationStatus), default=ApplicationStatus.Pending)
    applied_date = Column(DateTime(timezone=True), server_default=func.now())

    student = relationship("Student", back_populates="applications")
    job = relationship("Job", back_populates="applications")
