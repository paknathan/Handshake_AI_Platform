from sqlalchemy import Column, Integer, Boolean, Numeric, JSON, DateTime, ForeignKey
from sqlalchemy.sql import func
from db import Base


class StudentPreferences(Base):
    """A student's saved job and event preferences (at most one row each).

    Lists are stored as JSON arrays so values may safely contain commas
    (e.g. a city like "Washington, D.C."). The row is deleted automatically if
    the student is deleted (ON DELETE CASCADE).
    """
    __tablename__ = "student_preferences"

    id = Column(Integer, primary_key=True)
    student_id = Column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, unique=True
    )

    # Job preferences
    job_categories = Column(JSON, nullable=False, default=list)   # JobCategory values
    job_cities = Column(JSON, nullable=False, default=list)
    job_keywords = Column(JSON, nullable=False, default=list)     # target roles / titles
    min_salary = Column(Numeric(10, 2))
    remote_ok = Column(Boolean)                                   # NULL = no preference

    # Event preferences
    event_cities = Column(JSON, nullable=False, default=list)
    event_keywords = Column(JSON, nullable=False, default=list)

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
