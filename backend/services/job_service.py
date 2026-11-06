"""Searching and reading jobs (the student's view), and the search index the job-index worker keeps."""
import logging
from datetime import date
from decimal import Decimal

from bson.decimal128 import Decimal128
from pymongo.database import Database

from core import db as store
from core.exceptions import NotFoundError
from models import Company, Job, JobCategory
from services.loaders import attach_companies

log = logging.getLogger("job-index")


def _company_ids(db: Database, name: str) -> list[int]:
    return [raw["_id"] for raw in db.companies.find({"name": store.contains(name)}, {"_id": 1})]


def search_jobs(db: Database, q: str | None = None, category: JobCategory | None = None, city: str | None = None, *,
                title: str | None = None, company: str | None = None, min_salary: Decimal | float | None = None,
                skills: str | None = None, deadline_before: date | None = None, remote: bool = False,
                open_only: bool = False, order: str = "newest", limit: int = 0) -> list[Job]:
    """Jobs matching every filter that is given (all optional, combined with AND). This one function serves both the
    student's search page and the assistant's search tool, so they can never disagree.

      q                text matched against the job title OR the company name
      title, company   text matched against just one of them
      category, city   exact category; text matched against the location
      remote           the location mentions "remote"
      min_salary       salary at least this much
      skills           comma-separated words; a job matches if its title or description has ANY of them
      deadline_before  deadline on or before this date
      open_only        leave out jobs whose deadline has passed (jobs with no deadline stay in)
      order            "newest" (posting date, newest first) or "deadline" (soonest deadline first)
      limit            at most this many (0 = no limit)

    MongoDB has no joins, so a company-name match first finds the matching companies, then matches jobs by their ids.
    """
    conditions: list[dict] = []
    if q:
        conditions.append({"$or": [{"title": store.contains(q)}, {"company_id": {"$in": _company_ids(db, q)}}]})
    if title:
        conditions.append({"title": store.contains(title)})
    if company:
        conditions.append({"company_id": {"$in": _company_ids(db, company)}})
    if category:
        conditions.append({"category": JobCategory(category).value})
    if city:
        conditions.append({"location": store.contains(city)})
    if remote:
        conditions.append({"location": store.contains("remote")})
    if min_salary is not None:
        conditions.append({"salary": {"$gte": Decimal128(Decimal(str(min_salary)))}})
    terms = [t.strip() for t in (skills or "").split(",") if t.strip()]
    if terms:
        conditions.append({"$or": [{field: store.contains(t)} for t in terms for field in ("title", "description")]})
    if deadline_before:
        conditions.append({"deadline": {"$lte": store.day(deadline_before)}})
    if open_only:
        conditions.append({"$or": [{"deadline": None}, {"deadline": {"$gte": store.day(date.today())}}]})
    sort = [("deadline", 1), ("_id", 1)] if order == "deadline" else [("posting_date", -1), ("_id", -1)]
    jobs = store.find(db, Job, {"$and": conditions} if conditions else {}, sort=sort, limit=limit)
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
