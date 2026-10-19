"""Searching and reading jobs (the student's view)."""
from sqlalchemy import or_, select
from sqlalchemy.orm import contains_eager, joinedload

from exceptions import NotFoundError
from models import Company, Job, JobCategory
from sqlalchemy.orm import Session
from utils.text import like_pattern


def search_jobs(db: Session, q: str | None = None, category: JobCategory | None = None, city: str | None = None) -> list[Job]:
    stmt = select(Job).join(Job.company).options(contains_eager(Job.company))
    if q:
        like = like_pattern(q)
        stmt = stmt.where(or_(Job.title.ilike(like, escape="\\"), Company.name.ilike(like, escape="\\")))
    if category:
        stmt = stmt.where(Job.category == category)
    if city:
        stmt = stmt.where(Job.location.ilike(like_pattern(city), escape="\\"))
    return list(db.scalars(stmt.order_by(Job.posting_date.desc(), Job.id.desc())))


def get_job(db: Session, job_id: int) -> Job:
    job = db.scalar(select(Job).options(joinedload(Job.company)).where(Job.id == job_id))
    if job is None:
        raise NotFoundError("Job not found")
    return job
