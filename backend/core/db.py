"""
Database wiring for MongoDB: the shared client, the `get_db` FastAPI dependency,
integer ids (so the public API is unchanged from Lab 1), indexes, and a few small
helpers that every service uses.

Table definitions became document classes in models/; queries live in services/.
A service receives the `pymongo.database.Database` (named `db`) plus plain values.
"""
import logging
import re
import time
from datetime import date, datetime, timezone

from pymongo import ASCENDING, MongoClient
from pymongo.collation import Collation
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError  # noqa: F401  (DuplicateKeyError is re-exported for services)

from core.config import settings

log = logging.getLogger("db")

# One client per process (it is thread-safe and pools connections). tz_aware so every
# datetime read back is timezone-aware UTC.
client = MongoClient(settings.mongo_uri, tz_aware=True, serverSelectionTimeoutMS=5000)

# MySQL compared and sorted text case-insensitively; keep that behaviour for emails and names.
CI = Collation(locale="en", strength=2)


def get_database() -> Database:
    return client[settings.mongo_db_name]


def get_db():
    """FastAPI dependency that yields the database (the client pools connections for us)."""
    yield get_database()


def utcnow() -> datetime:
    """Current UTC time at millisecond precision (all MongoDB stores)."""
    moment = datetime.now(timezone.utc)
    return moment.replace(microsecond=moment.microsecond // 1000 * 1000)


# ---------- dates and search ----------

def day(value: date) -> datetime:
    """BSON has no date-only type: dates are stored as midnight UTC. Use this in filters."""
    return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)


def contains(term: str) -> dict:
    """Case-insensitive substring match, safe against regex injection. The MongoDB
    equivalent of Lab 1's like_pattern(); use as {"field": contains(term)}."""
    return {"$regex": re.escape(term), "$options": "i"}


# ---------- ids ----------

def next_id(db: Database, name: str) -> int:
    """Auto-increment integer ids per collection, so URLs and the frontend keep using ints."""
    row = db.counters.find_one_and_update(
        {"_id": name}, {"$inc": {"seq": 1}}, upsert=True, return_document=True
    )
    return row["seq"]


# ---------- generic document access (used by the services) ----------

def insert(db: Database, cls, **values):
    """Create a document of type `cls`; assigns the id. Raises DuplicateKeyError on a unique-index clash."""
    values["id"] = values.get("id") or next_id(db, cls.collection)
    obj = cls(**values)
    db[cls.collection].insert_one(obj.to_mongo())
    return obj


def get(db: Database, cls, doc_id):
    raw = db[cls.collection].find_one({"_id": doc_id}) if doc_id is not None else None
    return cls.from_mongo(raw) if raw else None


def find_one(db: Database, cls, query: dict):
    """The first document of type `cls` matching `query`, or None."""
    raw = db[cls.collection].find_one(query, collation=CI if _matches_email(query) else None)
    return cls.from_mongo(raw) if raw else None


def find(db: Database, cls, query: dict | None = None, sort: list | None = None, limit: int = 0) -> list:
    """Documents of type `cls` matching `query`, optionally sorted (`[(field, 1 or -1)]`) and limited. Text sorts
    are case-insensitive (the CI collation) so names order like they did on MySQL.
    """
    cursor = db[cls.collection].find(query or {}, collation=CI)
    if sort:
        cursor = cursor.sort(sort)
    if limit:
        cursor = cursor.limit(limit)
    return [cls.from_mongo(raw) for raw in cursor]


def exists(db: Database, cls, query: dict) -> bool:
    return db[cls.collection].count_documents(query, limit=1) > 0


def update(db: Database, obj, **changes):
    """Persist `changes` on `obj` (both in memory and in MongoDB). Raises DuplicateKeyError on a clash."""
    stored = obj.encode(changes)
    db[obj.collection].update_one({"_id": obj.id}, {"$set": stored})
    for name, value in changes.items():
        setattr(obj, name, obj.normalize(name, value))
    return obj


def _matches_email(query: dict) -> bool:
    """True when the query looks a user up by email. Those lookups must ignore case ("Ada@x.com" is "ada@x.com"),
    as they did on MySQL, so they use the case-insensitive collation that the unique email index is built with."""
    return "email" in query


# ---------- start-up ----------

def wait_ready(db: Database, timeout: float = 120.0, pause: float = 2.0) -> None:
    """Wait until MongoDB answers, then make sure the indexes exist. Called when a service or worker starts.

    In Kubernetes (and Docker Compose without ordering) every pod starts at the same time, so the database may not be there yet.
    Waiting here, instead of crashing and being restarted, gives a clean start with no restarts. Gives up (raises) after `timeout`
    seconds, so a database that is really down is still reported, and the platform's restart policy takes over."""
    deadline = time.monotonic() + timeout
    while True:
        try:
            client.admin.command("ping")
            break
        except PyMongoError as exc:
            if time.monotonic() >= deadline:
                raise
            log.warning("waiting for MongoDB (%s) ...", type(exc).__name__)
            time.sleep(pause)
    ensure_indexes(db)


# ---------- indexes ----------

def ensure_indexes(db: Database) -> None:
    """Idempotent. Unique indexes replace Lab 1's UNIQUE constraints; sessions expire via a TTL index."""
    ci = {"collation": CI}
    db.students.create_index([("email", ASCENDING)], unique=True, **ci)
    db.companies.create_index([("email", ASCENDING)], unique=True, **ci)
    db.jobs.create_index([("company_id", ASCENDING)])
    db.jobs.create_index([("posting_date", -1), ("_id", -1)])
    db.applications.create_index([("student_id", ASCENDING), ("job_id", ASCENDING)], unique=True)
    db.applications.create_index([("job_id", ASCENDING)])
    db.events.create_index([("company_id", ASCENDING)])
    db.events.create_index([("date", ASCENDING)])
    db.registrations.create_index([("student_id", ASCENDING), ("event_id", ASCENDING)], unique=True)
    db.registrations.create_index([("event_id", ASCENDING)])
    db.saved_jobs.create_index([("student_id", ASCENDING), ("job_id", ASCENDING)], unique=True)
    db.student_preferences.create_index([("student_id", ASCENDING)], unique=True)
    db.sessions.create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
    # Messaging (Kafka workers): a notification is made once per source event, and the record of handled
    # events is kept for a week (reprocessing after that is still safe, because the writes are idempotent).
    db.notifications.create_index([("event_id", ASCENDING)], unique=True)
    db.notifications.create_index([("student_id", ASCENDING), ("_id", -1)])
    db.processed_events.create_index([("processed_at", ASCENDING)], expireAfterSeconds=7 * 24 * 3600)
    db.job_index.create_index([("company_id", ASCENDING)])
    # Assistant memory: student_memory and conversations are keyed by student id; the consolidation audit is per student.
    db.memory_consolidations.create_index([("student_id", ASCENDING), ("at", -1)])
    # Part 6: one trace per assistant request (kept 14 days) and the record of every compaction.
    db.traces.create_index([("at", ASCENDING)], expireAfterSeconds=14 * 24 * 3600)
    db.traces.create_index([("student_id", ASCENDING), ("at", -1)])
    db.compactions.create_index([("student_id", ASCENDING), ("at", -1)])
