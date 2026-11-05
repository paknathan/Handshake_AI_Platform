"""
Copy the Lab 1 MySQL data into MongoDB (Lab 2, Part 3).

Every row keeps its integer id, so URLs, saved links and the frontend keep working;
password hashes are copied as they are (still bcrypt). The id counters are moved
past the highest copied id so new records continue the sequence.

Rules the old schema did not enforce but MongoDB's unique indexes do: one application
per (student, job) and one registration per (student, event). If MySQL holds duplicates
(the Lab 1 seed did), the lowest id is kept and the skipped ones are listed.

Uploaded files (resumes, profile pictures) found under backend/uploads/ are copied into
GridFS under the same file names, so the stored paths keep working. Use --uploads DIR
to read them from somewhere else.

Usage:
    docker compose up -d mongo
    docker compose --profile legacy up -d mysql     # Lab 1 database on host port 3307
    cd backend
    pip install -r requirements/migrate.txt         # pymysql is only needed for this script
    python -m tools.migrate_mysql_to_mongo          # refuses if MongoDB already has data
    python -m tools.migrate_mysql_to_mongo --reset  # drop the target collections first

MySQL connection: MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DB
(defaults: 127.0.0.1, 3307, handshake, changeme, p05_handshake).
"""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gridfs
import pymysql
import pymysql.cursors

from core.db import ensure_indexes, get_database
from models import (
    Application, Company, Event, Job, Registration, SavedJob, Student, StudentPreferences,
)

TABLES = [
    ("students", Student), ("companies", Company), ("jobs", Job), ("applications", Application),
    ("events", Event), ("registrations", Registration), ("saved_jobs", SavedJob),
    ("student_preferences", StudentPreferences),
]
UNIQUE_PAIRS = {"applications": ("student_id", "job_id"), "registrations": ("student_id", "event_id"),
                "saved_jobs": ("student_id", "job_id")}
JSON_COLUMNS = {"job_categories", "job_cities", "job_keywords", "event_cities", "event_keywords"}


def connect():
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"), port=int(os.getenv("MYSQL_PORT", "3307")),
        user=os.getenv("MYSQL_USER", "handshake"), password=os.getenv("MYSQL_PASSWORD", "changeme"),
        database=os.getenv("MYSQL_DB", "p05_handshake"), cursorclass=pymysql.cursors.DictCursor,
    )


def convert(row: dict, cls) -> dict:
    """MySQL value types -> the types the document classes expect."""
    out = {}
    for name, value in row.items():
        if name not in cls.fields:
            continue
        if isinstance(value, datetime):
            value = value.replace(tzinfo=timezone.utc)          # the MySQL container runs in UTC
        elif isinstance(value, timedelta) and name in cls.time_fields:
            value = (datetime.min + value).time()               # pymysql returns TIME as a timedelta
        elif name in JSON_COLUMNS and isinstance(value, (str, bytes)):
            value = json.loads(value)
        elif name == "remote_ok" and value is not None:
            value = bool(value)
        out[name] = value
    return out


UPLOAD_FOLDERS = [("resumes", "resumes"), ("pictures", "profile_pictures")]   # (GridFS bucket, folder on disk)
CONTENT_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg"}


def import_uploads(mongo, uploads: Path) -> dict:
    """Copy files from the Lab 1 uploads folder into GridFS; files already there are left alone."""
    copied = {}
    for bucket_name, folder in UPLOAD_FOLDERS:
        bucket = gridfs.GridFSBucket(mongo, bucket_name=bucket_name)
        count = 0
        for path in sorted((uploads / folder).glob("*")):
            if not path.is_file() or path.suffix not in CONTENT_TYPES:
                continue
            if mongo[f"{bucket_name}.files"].count_documents({"filename": path.name}, limit=1):
                continue
            bucket.upload_from_stream(path.name, path.read_bytes(), metadata={"contentType": CONTENT_TYPES[path.suffix]})
            count += 1
        copied[bucket_name] = count
    return copied


def migrate(reset: bool, uploads: Path) -> None:
    """Copy every table from the Lab 1 MySQL into MongoDB, then the uploaded files into GridFS. Duplicates that
    MongoDB's unique indexes would refuse are skipped and listed. At the end it checks that rows copied plus rows
    skipped equals the MySQL row count for every table, so nothing can silently go missing.
    """
    mongo = get_database()
    # Everything the app stores: the id counters restart, so leftovers (sessions, chat history, files) would
    # collide with, or point at, the copied records.
    targets = [cls.collection for _, cls in TABLES] + [
        "counters", "sessions", "conversations", "resumes.files", "resumes.chunks", "pictures.files", "pictures.chunks"]
    if reset:
        for name in targets:
            mongo[name].drop()
    elif any(mongo[cls.collection].count_documents({}, limit=1) for _, cls in TABLES):
        raise SystemExit("MongoDB already has data. Re-run with --reset to replace it.")
    ensure_indexes(mongo)

    report = []
    with connect() as conn, conn.cursor() as cur:
        for table, cls in TABLES:
            cur.execute(f"SELECT * FROM `{table}` ORDER BY id")
            rows = cur.fetchall()
            seen, docs, skipped = set(), [], []
            for row in rows:
                pair = UNIQUE_PAIRS.get(table)
                if pair:
                    key = tuple(row[c] for c in pair)
                    if key in seen:
                        skipped.append(row["id"])
                        continue
                    seen.add(key)
                if table == "student_preferences" and any(d.student_id == row["student_id"] for d in docs):
                    skipped.append(row["id"])
                    continue
                docs.append(cls(**convert(row, cls)))
            if docs:
                mongo[cls.collection].insert_many([d.to_mongo() for d in docs])
            top = max((d.id for d in docs), default=0)
            mongo.counters.replace_one({"_id": cls.collection}, {"_id": cls.collection, "seq": top}, upsert=True)
            report.append((table, len(rows), len(docs), skipped))

    print(f"{'collection':22}{'MySQL rows':>12}{'copied':>9}  skipped (duplicates)")
    for table, source, copied, skipped in report:
        print(f"{table:22}{source:>12}{copied:>9}  {len(skipped)}{' ids ' + str(skipped[:8]) + ('...' if len(skipped) > 8 else '') if skipped else ''}")
    for table, source, copied, skipped in report:
        assert copied + len(skipped) == source, f"{table}: rows went missing"
        assert mongo[dict((t, c) for t, c in TABLES)[table].collection].count_documents({}) == copied
    files = import_uploads(mongo, uploads)
    print(f"Uploaded files copied into GridFS from {uploads}: {files['resumes']} resume(s), {files['pictures']} picture(s).")
    print("Verified: copied + skipped equals the MySQL row count for every table, and MongoDB holds what was copied.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Copy the Lab 1 MySQL data into MongoDB.")
    parser.add_argument("--reset", action="store_true", help="drop the target collections first")
    parser.add_argument("--uploads", type=Path, default=Path(__file__).resolve().parents[1] / "uploads",
                        help="the Lab 1 uploads folder (default: backend/uploads)")
    args = parser.parse_args()
    migrate(args.reset, args.uploads)
