"""Searching and reading jobs (the student's view)."""
from pymongo.database import Database

from core import db as store
from core.exceptions import NotFoundError
from models import Job, JobCategory
from services.loaders import attach_companies


def search_jobs(db: Database, q: str | None = None, category: JobCategory | None = None, city: str | None = None) -> list[Job]:
    """Jobs matching an optional text, category and city, newest first. MongoDB has no joins, so a text search
    first finds the companies whose name matches, then matches jobs by title OR by those company ids.
    """
    query: dict = {}
    if q:
        company_ids = [raw["_id"] for raw in db.companies.find({"name": store.contains(q)}, {"_id": 1})]
        query["$or"] = [{"title": store.contains(q)}, {"company_id": {"$in": company_ids}}]
    if category:
        query["category"] = JobCategory(category).value
    if city:
        query["location"] = store.contains(city)
    jobs = store.find(db, Job, query, sort=[("posting_date", -1), ("_id", -1)])
    return attach_companies(db, jobs)


def get_job(db: Database, job_id: int) -> Job:
    job = store.get(db, Job, job_id)
    if job is None:
        raise NotFoundError("Job not found")
    attach_companies(db, [job])
    return job
