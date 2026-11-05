"""Searching and reading jobs (the student's view), and the search index the job-index worker keeps."""
import logging

from pymongo.database import Database

from core import db as store
from core.exceptions import NotFoundError
from models import Company, Job, JobCategory
from services.loaders import attach_companies

log = logging.getLogger("job-index")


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


def index_job(db: Database, payload: dict) -> None:
    """The job-index worker's job: (re)build the search entry for a job from a `job.created` event (collection
    `job_index`: lower-cased text to match against, ready for a faster search). It reads the job from the database
    instead of trusting the event, so it always indexes what is really stored. Idempotent: it replaces the entry
    for that job id, so running it twice leaves one entry."""
    job = store.get(db, Job, payload["job_id"])
    if job is None:
        log.warning("job %s no longer exists: nothing to index", payload["job_id"])
        return
    company = store.get(db, Company, job.company_id)
    parts = [job.title, company.name if company else "", job.location or "", job.category.value, job.description or ""]
    db.job_index.replace_one({"_id": job.id}, {
        "_id": job.id, "company_id": job.company_id, "title": job.title, "company_name": company.name if company else None,
        "location": job.location, "category": job.category.value, "search_text": " ".join(parts).lower(),
        "indexed_at": store.utcnow(),
    }, upsert=True)
    log.info("job %s indexed", job.id)
