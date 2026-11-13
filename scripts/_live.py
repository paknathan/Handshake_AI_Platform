"""Shared by trace_50.py and compaction_demo.py: talk to the running stack as one logged-in student, and read MongoDB."""
import http.cookiejar
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote_plus

from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "lab2" / "evidence"
SEED_PASSWORD = "Password123!"  # every seeded account (backend/tools/seed_generator.py)


class Tee:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file, self.stdout = open(path, "w", encoding="utf-8"), sys.stdout

    def write(self, text):
        self.stdout.write(text)
        self.file.write(text)

    def flush(self):
        self.stdout.flush()
        self.file.flush()


def database():
    user, password = os.environ.get("MONGO_USER", "handshake"), os.environ.get("MONGO_PASSWORD", "changeme")
    uri = os.environ.get("MONGO_URI") or f"mongodb://{quote_plus(user)}:{quote_plus(password)}@localhost:9052/?authSource=admin"
    return MongoClient(uri, tz_aware=True, serverSelectionTimeoutMS=8000)[os.environ.get("MONGO_DB", "p05_handshake")]


class Student:
    """A browser logged in as one student (its own cookie jar)."""

    def __init__(self, api: str, email: str, password: str = SEED_PASSWORD):
        self.api = api.rstrip("/")
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        status, body, _ = self.call("POST", "/auth/student/login", {"email": email, "password": password})
        if status != 200:
            raise SystemExit(f"could not log in as {email}: {status} {body}")
        self.me = body

    def call(self, method: str, path: str, body=None, timeout: float = 300):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(f"{self.api}{path}", data=data, method=method,
                                         headers={"Content-Type": "application/json"} if data else {})
        started = time.perf_counter()
        try:
            with self.opener.open(request, timeout=timeout) as response:
                status, raw, headers = response.status, response.read(), response.headers
        except urllib.error.HTTPError as err:
            status, raw, headers = err.code, err.read(), err.headers
        except (urllib.error.URLError, TimeoutError) as err:
            return 0, {"detail": str(err)}, {"ms": (time.perf_counter() - started) * 1000}
        try:
            parsed = json.loads(raw) if raw else None
        except ValueError:
            parsed = raw.decode(errors="replace")
        return status, parsed, {"ms": (time.perf_counter() - started) * 1000, "trace_id": headers.get("X-Trace-Id")}

    def chat(self, message: str):
        return self.call("POST", "/assistant/chat", {"message": message})


def pick_student(db, email: str | None) -> str:
    row = db.students.find_one({"email": email} if email else {}, sort=[("_id", 1)])
    if row is None:
        raise SystemExit("no such student: seed the database first (make seed) or pass --email")
    return row["email"]
