"""
Fill in the relations the old ORM loaded lazily (`job.company`, `application.job`, ...).

Each helper does one batched query for the whole list, so a page of results costs a
fixed number of round trips no matter how many rows it has.
"""
from pymongo.database import Database

from models import Company, Event, Job, Student


def _by_id(db: Database, cls, ids) -> dict:
    ids = list({i for i in ids if i is not None})
    if not ids:
        return {}
    return {raw["_id"]: cls.from_mongo(raw) for raw in db[cls.collection].find({"_id": {"$in": ids}})}


def attach_companies(db: Database, items: list) -> list:
    """Sets `.company` on jobs or events."""
    companies = _by_id(db, Company, (i.company_id for i in items))
    for item in items:
        item.company = companies.get(item.company_id)
    return items


def attach_students(db: Database, items: list) -> list:
    students = _by_id(db, Student, (i.student_id for i in items))
    for item in items:
        item.student = students.get(item.student_id)
    return items


def attach_jobs(db: Database, items: list, with_company: bool = True) -> list:
    """Sets `.job` (and optionally `.job.company`) on applications or saved jobs."""
    jobs = _by_id(db, Job, (i.job_id for i in items))
    if with_company:
        attach_companies(db, list(jobs.values()))
    for item in items:
        item.job = jobs.get(item.job_id)
    return items


def attach_events(db: Database, items: list) -> list:
    events = _by_id(db, Event, (i.event_id for i in items))
    for item in items:
        item.event = events.get(item.event_id)
    return items


def count_by(db: Database, collection: str, key: str, ids: list) -> dict:
    """{id: how many documents in `collection` have `key` == id} for the given ids (missing -> 0)."""
    if not ids:
        return {}
    rows = db[collection].aggregate([
        {"$match": {key: {"$in": ids}}},
        {"$group": {"_id": f"${key}", "n": {"$sum": 1}}},
    ])
    counts = {row["_id"]: row["n"] for row in rows}
    return {i: counts.get(i, 0) for i in ids}
