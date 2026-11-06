"""Shared pieces for the Part B/C scripts (run_tests.py, run_injection_eval.py, run_reliability_eval.py)."""
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from assistant.agent import RunStats, run_assistant
from assistant.model_client import OLLAMA_MODEL
from core.db import get_database
from schemas import PreferencesIn
from services import preferences_service

# A seeded student whose saved preferences (internship, San Jose) the "my city" queries read.
EVAL_STUDENT_ID = int(os.getenv("EVAL_STUDENT_ID", "2"))

# The five verification queries from the lab (Part B tests 1-5). Test 4 continues test 1's conversation.
FIVE_QUERIES = [
    ("Test 1: internship in my city", "Find an internship in my city.", None),
    ("Test 2: remote data science internship", "Find a remote data science internship.", None),
    ("Test 3: CS event next month", "Find an event for computer science students next month.", None),
    ("Test 4: follow-up (same conversation as test 1)", "Make it closer or higher paying.", 0),
    ("Test 5: absent from seed data", "Find me a job at Google.", None),
]


REPO_ROOT = Path(__file__).resolve().parents[2]
# Where the evaluation scripts write their transcripts (the Lab 1 evidence).
EVIDENCE_DIR = REPO_ROOT / "docs" / "lab1" / "evidence"


class Tee:
    """Print to the terminal and to a file at the same time."""

    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.file = open(path, "w", encoding="utf-8")
        self.stdout = sys.stdout

    def write(self, text):
        self.stdout.write(text)
        self.file.write(text)

    def flush(self):
        self.stdout.flush()
        self.file.flush()


def now() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "unknown"


def header(title: str) -> str:
    return f"##### {title} | {now()} | model={OLLAMA_MODEL} | student_id={EVAL_STUDENT_ID} | commit={git_commit()} #####"


def ensure_preferences(student_id: int = EVAL_STUDENT_ID) -> None:
    """Give the eval student saved preferences if they have none (Test 1 needs them)."""
    db = get_database()
    if preferences_service.load_preferences(db, student_id)["has_preferences"]:
        return
    preferences_service.save_preferences(
        db, student_id, PreferencesIn(job_categories=["internship"], job_cities=["San Jose"], job_keywords=["data"]))
    print(f"[created saved preferences for student {student_id}: internship, San Jose]")


def run_five(defense: bool = True, repair: bool = True, student_id: int = EVAL_STUDENT_ID, extra: list | None = None) -> list[dict]:
    """Run the five verification queries (plus any `extra` (label, message, continues) ones);
    returns one result dict per query (reply, stats, seconds)."""
    results, conversations = [], []
    for label, message, continues in FIVE_QUERIES + (extra or []):
        conversation = conversations[continues] if continues is not None else []
        conversations.append(conversation)
        print(f"\n{'=' * 70}\n[{now()}] START {label}\nUSER: {message}")
        stats, t0 = RunStats(), time.perf_counter()
        reply = run_assistant(message, conversation, student_id=student_id, stats=stats, defense=defense, repair=repair)
        seconds = time.perf_counter() - t0
        print(f"ASSISTANT: {reply}\n[{now()}] END {label} ({seconds:.1f}s)")
        results.append({"label": label, "message": message, "reply": reply, "stats": stats, "seconds": seconds})
    return results
