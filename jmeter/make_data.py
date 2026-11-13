#!/usr/bin/env python3
"""
Lab 2, Part 5: writes the CSV data for one JMeter plan from the live MongoDB (jmeter/data/, not committed).

    backend/venv/bin/python jmeter/make_data.py <login|job_search|apply|event|assistant> --users N --loops L

One row per JMeter thread, so every thread is a different seeded student (password Password123!). The rows are
chosen so the requests can succeed; a failure in the results is then the system's, not the test data's:

    login       every student (email, password)
    job_search  email, password, q0..q{L-1}, city0..city{L-1}         (search words and cities, SEED=5)
    apply       email, password, job0..job{L-1}  jobs still open (deadline not passed) that this student has not
                applied to, and that no earlier run of this script handed out (data/used_apply.txt)
    event       email, password, city0.., ev0..  events the student is eligible for (their major, or "All majors"),
                not registered for, not handed out before (data/used_event.txt)
    assistant   email, password, m0..         students with no stored conversation who were not used by an earlier
                assistant level (data/used_assistant.txt). Logging in ends a stored conversation, and ending one asks
                the memory worker to learn from it with the same Ollama, which would add hidden load to the test.

Also writes data/resume.pdf (a small valid PDF) for the apply plan. Rows are drawn with SEED=5.
"""
import argparse
import csv
import random
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from _live import SEED_PASSWORD, database  # noqa: E402

DATA = ROOT / "jmeter" / "data"
SEED = 5
SEARCH_WORDS = ["engineer", "data", "software", "analyst", "manager", "developer", "intern", "designer",
                "scientist", "marketing", "sales", "consultant"]
CITIES = ["San Jose", "Santa Clara", "Palo Alto"]
QUESTIONS = ["Find events in San Jose.", "Find me internships in Santa Clara.", "Any upcoming career events?",
             "Find full-time data jobs.", "Find on-campus jobs."]

RESUME = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
          b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n")


def as_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value[:10])
    return None


def used(name):
    path = DATA / f"used_{name}.txt"
    return path, set(path.read_text().split()) if path.exists() else set()


def write(name, header, rows):
    path = DATA / f"{name}.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"wrote {path.relative_to(ROOT)}: {len(rows)} rows")


def pick_items(students, candidates_for, loops, used_set, rng, need):
    """Give each student `loops` distinct items from candidates_for(student) not in used_set (keys 'sid:item')."""
    rows, keys = [], []
    for s in students:
        options = [i for i in candidates_for(s) if f"{s['_id']}:{i}" not in used_set]
        if len(options) < loops:
            continue
        chosen = rng.sample(options, loops)
        rows.append((s, chosen))
        keys += [f"{s['_id']}:{i}" for i in chosen]
        if len(rows) == need:
            break
    if len(rows) < need:
        raise SystemExit(f"only {len(rows)} of {need} students have {loops} usable items: reseed (make seed-load)")
    return rows, keys


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("plan", choices=["login", "job_search", "apply", "event", "assistant"])
    parser.add_argument("--users", type=int, required=True)
    parser.add_argument("--loops", type=int, required=True)
    args = parser.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "resume.pdf").write_bytes(RESUME)
    db = database()
    rng = random.Random(f"{SEED}-{args.plan}-{args.users}")
    students = list(db.students.find({}, {"email": 1, "major": 1}).sort("_id", 1))
    if len(students) < args.users:
        raise SystemExit(f"{args.users} users need {args.users} students, the database has {len(students)}: "
                         "seed the load data set first (make seed-load)")
    L = args.loops

    if args.plan == "login":
        write("login", ["email", "password"], [(s["email"], SEED_PASSWORD) for s in students])
        return

    if args.plan == "job_search":
        picked = rng.sample(students, args.users)
        write("job_search", ["email", "password"] + [f"q{i}" for i in range(L)] + [f"city{i}" for i in range(L)],
              [[s["email"], SEED_PASSWORD] + [rng.choice(SEARCH_WORDS) for _ in range(L)]
               + [rng.choice(CITIES) for _ in range(L)] for s in picked])
        return

    if args.plan == "apply":
        # The services run in UTC and refuse a job whose deadline is before *their* today. Using the Mac's local
        # date here let jobs due "today" (local) through after midnight UTC, and the API refused them (Nov 12 run).
        today = datetime.now(timezone.utc).date()
        open_jobs = [j["_id"] for j in db.jobs.find({}, {"deadline": 1})
                     if as_date(j.get("deadline")) is None or as_date(j.get("deadline")) >= today]
        applied = {f"{a['student_id']}:{a['job_id']}" for a in db.applications.find({}, {"student_id": 1, "job_id": 1})}
        path, done = used("apply")
        order = students[:]
        rng.shuffle(order)
        rows, keys = pick_items(order, lambda s: open_jobs, L, applied | done, rng, args.users)
        write("apply", ["email", "password"] + [f"job{i}" for i in range(L)],
              [[s["email"], SEED_PASSWORD] + chosen for s, chosen in rows])
        print(f"  {len(open_jobs)} open jobs, {len(applied)} existing applications excluded")
    elif args.plan == "event":
        events = list(db.events.find({}, {"eligibility": 1}))
        registered = {f"{r['student_id']}:{r['event_id']}" for r in db.registrations.find({}, {"student_id": 1, "event_id": 1})}
        path, done = used("event")
        order = students[:]
        rng.shuffle(order)

        def eligible(s):
            return [e["_id"] for e in events if e.get("eligibility") in (None, "", "All majors", s.get("major"))]

        rows, keys = pick_items(order, eligible, L, registered | done, rng, args.users)
        write("event", ["email", "password"] + [f"city{i}" for i in range(L)] + [f"ev{i}" for i in range(L)],
              [[s["email"], SEED_PASSWORD] + [rng.choice(CITIES) for _ in range(L)] + chosen for s, chosen in rows])
    else:  # assistant
        talked = {c["_id"] for c in db.conversations.find({}, {"_id": 1})}
        path, done = used("assistant")
        fresh = [s for s in students if s["_id"] not in talked and str(s["_id"]) not in done]
        if len(fresh) < args.users:
            raise SystemExit(f"only {len(fresh)} students without a conversation are left: reseed (make seed-load)")
        picked = fresh[:args.users]
        write("assistant", ["email", "password"] + [f"m{i}" for i in range(L)],
              [[s["email"], SEED_PASSWORD] + [QUESTIONS[(n + i) % len(QUESTIONS)] for i in range(L)]
               for n, s in enumerate(picked)])
        keys = [str(s["_id"]) for s in picked]
    with open(path, "a") as f:
        f.write("\n".join(keys) + "\n")


if __name__ == "__main__":
    main()
