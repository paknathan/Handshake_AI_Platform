#!/usr/bin/env python3
"""
Lab 2, Part 3: seed one student's learned memory with 60+ entries, consolidate it through Kafka, and verify the result.

    make up && ollama serve                            # the stack (Kafka, MongoDB, the memory worker) and the model
    backend/venv/bin/python scripts/seed_memory.py     # first student in the database
    backend/venv/bin/python scripts/seed_memory.py --email s.ada@example.com
    backend/venv/bin/python scripts/seed_memory.py --inline   # no Kafka: run the consolidation in this process
                                                              # (needs the backend venv and Ollama on localhost:11434)

What it does:
  1. writes 62 entries into student_memory for the student: 4 deliberate contradictions (an older and a newer fact),
     3 groups of exact duplicates (7 entries), 3 pairs of paraphrased duplicates, and 41 other facts;
  2. prints them ("before");
  3. publishes p05.memory.consolidate to Kafka (docker exec into p05-kafka), so the memory worker does the work;
  4. waits for the worker, prints the result ("after") and every decision recorded in memory_consolidations;
  5. checks: fewer than 40 entries, duplicates merged, contradictions resolved (the newer fact kept, the older gone).

The transcript goes to docs/lab2/evidence/memory_consolidation.txt and the full record (before, after, decisions,
checks) to docs/lab2/evidence/memory_consolidation.json. Re-running replaces the student's memory with the seed again.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "lab2" / "evidence"
TOPIC = "p05.memory.consolidate"
MAX_ENTRIES = 40
HISTORY = re.compile(r"\b(moved|changed|updated|previously|no longer|instead of|rather than|from .{1,30} to)\b", re.I)

# (old fact, newer fact that contradicts it, words that mark the old fact, words that mark the new fact)
CONTRADICTIONS = [
    (("08-20", "education", "Expected graduation is May 2027"),
     ("10-28", "education", "Expected graduation moved to December 2026"), ("May 2027",), ("December 2026", "Dec 2026")),
    (("08-22", "preference", "Minimum acceptable salary is $60,000 a year"),
     ("10-15", "preference", "Minimum acceptable salary is now $85,000 a year"), ("60,000", "60000", "60k"), ("85,000", "85000", "85k")),
    (("08-25", "preference", "Prefers large companies with more than 10,000 employees"),
     ("11-02", "preference", "Now prefers startups with fewer than 200 employees"), ("10,000", "10000", "10k"), ("200",)),
    (("09-01", "constraint", "Can work at most 10 hours a week during the semester"),
     ("10-30", "constraint", "Can work up to 20 hours a week during the semester"), ("10 hours", "10 hrs"), ("20 hours", "20 hrs")),
]
# Exact duplicates: (category, text, dates it was learned on, a word only this fact uses)
DUPLICATES = [
    ("skill", "Knows SQL and pandas", ["08-21", "09-14", "10-09"], "pandas"),
    ("constraint", "Is an international student on an F-1 visa", ["08-23", "10-02"], "F-1"),
    ("preference", "Prefers internships over full-time roles", ["09-05", "10-21"], "full-time"),
]
# The same fact in different words: only the model can see these (reported, not asserted).
PARAPHRASES = [
    (("09-03", "preference", "Enjoys building data visualizations"), ("10-11", "preference", "Likes making dashboards and charts")),
    (("08-28", "preference", "Wants to work in San Jose"), ("10-19", "preference", "Would like a job located in San Jose")),
    (("09-09", "goal", "Is interested in healthcare analytics"), ("10-24", "goal", "Wants a health-tech data role")),
]
OTHERS = [
    ("08-20", "education", "Majors in Statistics"),
    ("08-20", "education", "Minors in Computer Science"),
    ("09-12", "education", "Took a distributed systems course (DATA 260)"),
    ("10-03", "education", "Completed a campus SQL certification workshop"),
    ("08-21", "skill", "Knows Python"),
    ("08-21", "skill", "Knows R"),
    ("09-02", "skill", "Has used Tableau"),
    ("09-02", "skill", "Is good with Excel pivot tables"),
    ("09-16", "skill", "Uses Git for class projects"),
    ("09-18", "skill", "Has basic scikit-learn experience"),
    ("10-06", "skill", "Did A/B testing in a statistics class"),
    ("10-13", "skill", "Has some exposure to Spark"),
    ("10-26", "skill", "Is learning Docker"),
    ("08-24", "goal", "Wants a data analyst internship for summer 2027"),
    ("08-24", "goal", "Long-term goal is to become a data scientist"),
    ("09-20", "goal", "Wants to build a portfolio of three projects"),
    ("10-07", "goal", "Is looking for a mentor in industry"),
    ("10-17", "goal", "Wants to improve at technical interviews"),
    ("08-26", "preference", "Prefers hybrid work"),
    ("08-27", "preference", "Would also consider Santa Clara"),
    ("08-27", "preference", "Would also consider Palo Alto"),
    ("09-07", "preference", "Prefers morning interviews"),
    ("09-10", "preference", "Prefers employers that sponsor visas"),
    ("09-22", "preference", "Prefers teams that use Python"),
    ("10-01", "preference", "Is interested in fintech"),
    ("10-12", "preference", "Does not want sales roles"),
    ("10-22", "preference", "Likes companies with a strong mentoring culture"),
    ("09-04", "constraint", "Has no car"),
    ("09-04", "constraint", "Commutes by VTA light rail"),
    ("09-25", "constraint", "Is available to start in June 2027"),
    ("10-04", "constraint", "Needs CPT authorization before starting an internship"),
    ("10-18", "constraint", "Cannot work weekends during finals week"),
    ("08-29", "other", "Speaks English and Spanish"),
    ("09-11", "other", "Is a member of the data science club"),
    ("09-24", "other", "Volunteers at a food bank on Saturdays"),
    ("10-08", "other", "Plays chess"),
    ("10-14", "other", "Attended the fall career fair"),
    ("10-25", "other", "Presented a poster at a student research day"),
    ("11-01", "other", "Asked about resume reviews twice"),
    ("11-03", "other", "Prefers short answers from the assistant"),
    ("11-04", "other", "Is preparing for a data analyst interview"),
]


def seed_entries() -> list[dict]:
    rows = []
    for old, new, _, _ in CONTRADICTIONS:
        rows += [old, new]
    for category, text, dates, _ in DUPLICATES:
        rows += [(d, category, text) for d in dates]
    for a, b in PARAPHRASES:
        rows += [a, b]
    rows += OTHERS
    rows.sort(key=lambda r: r[0])  # in the order they were learned, as a real memory would be
    return [{"date": f"2026-{d}", "category": c, "description": t} for d, c, t in rows]


# ---------------------------------------------------------------- output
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


def heading(text: str) -> None:
    print(f"\n{'=' * 78}\n{text}\n{'=' * 78}")


def show(entries: list[dict]) -> None:
    for n, e in enumerate(entries, 1):
        print(f"  [{n:2}] {e['date']} | {e['category']:<10} | {e['description']}")


# ---------------------------------------------------------------- checks
def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower()).split())


def check(after: list[dict]) -> list[tuple[str, bool, str]]:
    texts = [e["description"] for e in after]
    results = [(f"fewer than {MAX_ENTRIES} entries", len(after) < MAX_ENTRIES, f"{len(after)} entries")]
    for category, text, dates, word in DUPLICATES:
        exact = sum(_norm(t) == _norm(text) for t in texts)
        mentions = [t for t in texts if word.lower() in t.lower()]
        # Exactly one: merged, and not lost (the second real run passed an earlier "at most one" check with zero).
        results.append((f"duplicate merged and kept: \"{text}\" (x{len(dates)})", exact <= 1 and len(mentions) == 1,
                        f"{len(mentions)} entry mentions '{word}'" + (f": {mentions}" if len(mentions) > 1 else "")))
    for old, new, old_mark, new_mark in CONTRADICTIONS:
        def has(t, marks):
            return any(m.lower() in t.lower() for m in marks)
        with_new = [t for t in texts if has(t, new_mark)]
        # The old value may only survive as history inside the entry that states the new one ("moved from May 2027 to
        # December 2026"). An entry that states both as current facts ("at most 10 hours ..., up to 20 hours") is NOT
        # resolved: the first real run had exactly that and an earlier, looser version of this check passed it.
        stale = [t for t in texts if has(t, old_mark) and not (has(t, new_mark) and HISTORY.search(t))]
        ok = bool(with_new) and not stale
        why = "newer fact kept, older one gone" if ok else (f"older fact still stated: {stale}" if stale else "newer fact missing")
        results.append((f"contradiction resolved: \"{old[2]}\" -> \"{new[2]}\"", ok, why))
    return results


# ---------------------------------------------------------------- trigger
def publish_via_kafka(student_id: int) -> str:
    event = {"event_id": str(uuid.uuid4()), "type": TOPIC,
             "occurred_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
             "trace_id": str(uuid.uuid4()), "payload": {"student_id": student_id, "reason": "seed_memory.py"}}
    line = f"{student_id}|{json.dumps(event, separators=(',', ':'))}\n"
    cmd = ["docker", "exec", "-i", "p05-kafka", "/opt/kafka/bin/kafka-console-producer.sh", "--bootstrap-server",
           "localhost:9092", "--topic", TOPIC, "--property", "parse.key=true", "--property", "key.separator=|"]
    out = subprocess.run(cmd, input=line, capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"could not publish to {TOPIC}: {out.stderr.strip() or out.stdout.strip()}")
    return event["event_id"]


def run_inline(student_id: int) -> None:
    sys.path.insert(0, str(ROOT / "backend"))
    from core.db import get_database  # noqa: E402  (the backend reads MONGO_* from the environment, like the stack)
    from assistant import memory  # noqa: E402
    memory.run_consolidation(get_database(), student_id, reason="seed_memory.py --inline")


# ---------------------------------------------------------------- main
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--email", help="the student to seed (default: the first student in the database)")
    parser.add_argument("--inline", action="store_true", help="consolidate in this process instead of through Kafka")
    parser.add_argument("--timeout", type=int, default=900, help="seconds to wait for the worker (default 900)")
    args = parser.parse_args()

    user, password = os.environ.get("MONGO_USER", "handshake"), os.environ.get("MONGO_PASSWORD", "changeme")
    uri = os.environ.get("MONGO_URI") or f"mongodb://{quote_plus(user)}:{quote_plus(password)}@localhost:9052/?authSource=admin"
    db = MongoClient(uri, tz_aware=True, serverSelectionTimeoutMS=8000)[os.environ.get("MONGO_DB", "p05_handshake")]

    student = db.students.find_one({"email": args.email} if args.email else {}, sort=[("_id", 1)])
    if student is None:
        raise SystemExit("no such student: seed the database first (make seed) or pass --email")
    sid = student["_id"]
    entries = seed_entries()
    assert len(entries) >= 60

    sys.stdout = Tee(EVIDENCE / "memory_consolidation.txt")
    heading(f"Seed: student {sid} ({student.get('name', '?')}), {len(entries)} entries, "
            f"{len(CONTRADICTIONS)} contradictions, {sum(len(d[2]) for d in DUPLICATES)} exact duplicates "
            f"in {len(DUPLICATES)} groups, {len(PARAPHRASES)} paraphrased pairs")
    db.student_memory.update_one({"_id": sid}, {"$set": {"entries": entries, "updated_at": datetime.now(timezone.utc)},
                                                "$setOnInsert": {"sources": [], "created_at": datetime.now(timezone.utc)},
                                                "$inc": {"version": 1}}, upsert=True)
    print(f"Run at {datetime.now().isoformat(timespec='seconds')}. BEFORE (student_memory, one entry per line):")
    show(entries)

    started = datetime.now(timezone.utc)
    heading("Consolidate" + (" (in this process)" if args.inline else f" (Kafka topic {TOPIC} -> p05-memory-worker)"))
    if args.inline:
        run_inline(sid)
    else:
        print(f"published event {publish_via_kafka(sid)} with key {sid}; waiting for the memory worker ", end="", flush=True)
        deadline = time.monotonic() + args.timeout
        while time.monotonic() < deadline:
            row = db.student_memory.find_one({"_id": sid}, {"consolidated_at": 1})
            if row.get("consolidated_at") and row["consolidated_at"] >= started:
                break
            print(".", end="", flush=True)
            time.sleep(5)
        else:
            print("\ntimed out: is p05-memory-worker running and Ollama up? (docker logs p05-memory-worker)")
            return 1
        print()

    audit = db.memory_consolidations.find_one({"student_id": sid}, sort=[("at", -1)])
    after = db.student_memory.find_one({"_id": sid})["entries"]
    print(f"method: {audit['method']}   model: {audit['model']}   took {audit['seconds']} s   "
          f"{audit['count_before']} -> {audit['count_after']} entries")
    for err in audit.get("errors") or []:
        print(f"  rejected model answer (then repaired): {err}")

    heading("AFTER (student_memory)")
    show(after)

    heading("Decisions (memory_consolidations.decisions; ids are the [n] of BEFORE)")
    for d in audit["decisions"]:
        kept = f" kept [{d['kept']}]" if d.get("kept") else ""
        print(f"  {d['by']:<5} {d['action']:<22} {d['ids']}{kept}  {d.get('reason', '')}")

    heading("Checks")
    results = check(after)
    for name, ok, why in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {why}")
    passed = sum(ok for _, ok, _ in results)
    print(f"\n{passed}/{len(results)} checks passed.")
    print("Paraphrased pairs (judged by the model, not asserted):")
    for a, b in PARAPHRASES:
        print(f"  \"{a[2]}\" / \"{b[2]}\"")

    record = {"student_id": sid, "run_at": started.isoformat(), "method": audit["method"], "model": audit["model"],
              "seconds": audit["seconds"], "errors": audit.get("errors"), "before": entries, "after": after,
              "decisions": audit["decisions"], "checks": [{"check": n, "passed": ok, "detail": w} for n, ok, w in results]}
    (EVIDENCE / "memory_consolidation.json").write_text(json.dumps(record, indent=2, default=str))
    print(f"\nSaved {EVIDENCE.relative_to(ROOT)}/memory_consolidation.txt and .json")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
