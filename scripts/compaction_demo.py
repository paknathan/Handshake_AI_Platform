#!/usr/bin/env python3
"""
Lab 2, Part 6 (compaction): fill a conversation, compact it, report the token counts before and after, and prove
recall afterwards.

    make up && make compaction-demo                 (Ollama running; a few minutes)
    backend/venv/bin/python scripts/compaction_demo.py [--email s@x.com] [--api http://localhost:9050/api]

As one seeded student: /new, then several questions that make the assistant search and read job details (so the
history fills with tool results), printing the token use after each; then /compact (the reply gives the estimated
tokens before and after, and the summary); then a recall question about a job read in detail BEFORE the compaction.
Recall passes if the answer names that job's id or title. Output: docs/lab2/evidence/compaction_demo.txt
"""
import argparse
import re
import sys
import time

from _live import EVIDENCE, Student, Tee, database, pick_student

STEPS = [
    "Find me internships in San Jose.",  # a city, so the model searches instead of asking for preferences
    # a real open job by its ID; run 2 showed "Tell me about job N" was misread as "the Nth search result"
    "Give me the full details of the job with ID {job_id}: its description, salary and deadline.",
    "Find upcoming career events.",
    "Find full-time jobs in Palo Alto.",
    "Find jobs that mention Python.",
]
RECALL = "Earlier I asked you about one job in detail. Which one was it? Give its job ID and title."


def usage_line(body: dict) -> str:
    u = (body or {}).get("usage") or {}
    if not u:
        return "usage: (none)"
    return (f"context {u['context_tokens']:,}/{u['context_window']:,} tokens ({u['context_percent']}%)"
            f"{'  WARNING' if u.get('warning') else ''}  last turn: {u.get('turn_prompt_tokens')} in, "
            f"{u.get('turn_completion_tokens')} out")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--email")
    parser.add_argument("--api", default="http://localhost:9050/api")
    args = parser.parse_args()
    db = database()
    sys.stdout = Tee(EVIDENCE / "compaction_demo.txt")
    # Default: a student with no learned memory, so remembered constraints (salary, city) do not empty every search.
    email = args.email or next((s["email"] for s in db.students.find({}, {"email": 1}).sort("_id", 1)
                                if not db.student_memory.find_one({"_id": s["_id"], "entries.0": {"$exists": True}})), None)
    student = Student(args.api, pick_student(db, email))
    sid = student.me["id"]
    job = db.jobs.find_one({"deadline": {"$gte": __import__("datetime").datetime.now(__import__("datetime").timezone.utc)}},
                           sort=[("_id", 1)]) or db.jobs.find_one({}, sort=[("_id", 1)])
    print(f"Run at {time.strftime('%Y-%m-%d %H:%M:%S')} as student {sid}\n")
    student.chat("/new")

    for question in STEPS:
        question = question.format(job_id=job["_id"])
        status, body, meta = student.chat(question)
        print(f"STUDENT: {question}\nASSISTANT ({status}, {meta['ms']:.0f} ms): {(body or {}).get('reply', body)}\n  {usage_line(body)}\n")

    # Which job did the assistant read in detail? (from the stored tool results, before they are compacted away)
    row = db.conversations.find_one({"_id": sid}) or {}
    details = [m["content"] for m in row.get("messages", []) if m.get("role") == "tool" and m.get("tool_name") == "get_job_details"]
    found = re.search(r"Job ID: (\d+)\s+Title: ([^\n]+)", details[0]) if details else None
    expected = (found.group(1), found.group(2).strip()) if found else None
    print(f"Messages stored before compaction: {len(row.get('messages', []))}. "
          f"Job read in detail: {f'#{expected[0]} {expected[1]}' if expected else '(none: the model did not call get_job_details)'}\n")

    status, body, _ = student.chat("/compact")
    print(f"STUDENT: /compact\nASSISTANT: {(body or {}).get('reply', body)}\n  {usage_line(body)}\n")
    record = db.compactions.find_one({"student_id": sid}, sort=[("at", -1)])
    if record:
        print(f"compactions record: {record['before_messages']} -> {record['after_messages']} messages, "
              f"{record['before_tokens']:,} -> {record['after_tokens']:,} tokens (estimated, same scale)\n")

    status, body, meta = student.chat(RECALL)
    answer = (body or {}).get("reply", "")
    print(f"STUDENT: {RECALL}\nASSISTANT ({status}, {meta['ms']:.0f} ms): {answer}\n  {usage_line(body)}\n")
    if expected:
        # whole ids only: run 3 "passed" because the "1" of job #1 matched inside "194"
        recalled = bool(re.search(rf"(?<!\d){expected[0]}(?!\d)", answer)) or expected[1].lower() in answer.lower()
        print(f"RECALL {'PASS' if recalled else 'FAIL'}: expected job #{expected[0]} ({expected[1]}) in the answer.")
        others = [n for n in re.findall(r"\b\d{1,5}\b", answer) if n != expected[0] and db.jobs.count_documents({"_id": int(n)}) == 0]
        if others:
            print(f"  note: the answer also mentions ids that are not real jobs: {others} (invented)")
    else:
        print("RECALL not checked: no job was read in detail before the compaction (rerun, or ask about a job by ID).")
    print("\nSaved docs/lab2/evidence/compaction_demo.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
