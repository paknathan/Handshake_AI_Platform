from sqlalchemy import Column, Integer, String, Text, Date, DateTime, Float
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from db import Base


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(120), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    college_name = Column(String(150))
    date_of_birth = Column(Date)
    city = Column(String(80))
    state = Column(String(80))
    country = Column(String(80))
    career_objective = Column(Text)
    degree = Column(String(100))
    major = Column(String(100))
    graduation_year = Column(Integer)
    cgpa = Column(Float)
    experience = Column(Text)
    skills = Column(Text)  # comma-separated, e.g. "Python, SQL, React"
    profile_picture = Column(String(255))
    phone = Column(String(20))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    applications = relationship("Application", back_populates="student")
    registrations = relationship("Registration", back_populates="student")
    saved_jobs = relationship("SavedJob", back_populates="student")
