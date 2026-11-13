#!/usr/bin/env python3
"""
Lab 2, Part 6 (tracing): send N assistant requests through the gateway and find which stage dominates latency.

    make up && make trace-50                                   (Ollama running; about 10-25 minutes for 50)
    backend/venv/bin/python scripts/trace_50.py --n 50 [--email s@x.com] [--api http://localhost:9050/api]
    backend/venv/bin/python scripts/trace_50.py --show <trace_id>          print one stored trace, span by span

Every request is traced by the assistant service (stored in MongoDB `traces`): total time, and the time in each stage
(queue_wait, model_inference, tool_execution, database, other). This script sends a mix of questions as one seeded
student, reads the 50 traces back, and reports per stage the mean, p50, p95 and share of the total, which stage
dominates, one successful trace in full, and any failed one. A failed trace can be produced on purpose: quit Ollama
and run with --n 1 (the request fails fast, and its trace shows where the time went and why it failed).

Output: docs/lab2/evidence/trace_50.txt and trace_50.json.
"""
import argparse
import json
import statistics
import sys
import time

from _live import EVIDENCE, Student, Tee, database, pick_student

STAGES = ("queue_wait", "model_inference", "tool_execution", "database", "other")
QUESTIONS = [
    "Find me internships in San Jose.",
    "Any upcoming career events?",
    "What are my saved preferences?",
    "Find full-time data jobs.",
    "Find me a job at Google.",
    "Tell me about the first job you found.",
    "Find events in Palo Alto next month.",
    "Find part-time jobs paying over $20,000.",
    "Hello! What can you help me with?",
    "Find on-campus jobs.",
]


def pct(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(q * (len(values) - 1))))] if values else 0.0


def show(trace: dict) -> None:
    print(f"trace {trace['_id']}  status={trace['status']}  total={trace['total_ms']:.0f} ms  kind={trace['kind']}  "
          f"message={trace.get('message')!r}")
    if trace.get("error"):
        print(f"  error: {trace['error']}")
    print("  per stage: " + ", ".join(f"{s} {trace['stages'].get(s, 0):.0f} ms" for s in STAGES))
    print(f"  model calls: {trace.get('model_calls')}  tools: {trace.get('tools')}  retries: {trace.get('tool_retries')}  "
          f"tokens: {trace.get('tokens')}")
    print("  spans in order:")
    for sp in trace["spans"]:
        print(f"    {sp['stage']:<16} {sp['name']:<26} {sp['ms']:>9.1f} ms")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--n", type=int, default=50)
    parser.add_argument("--email", help="seeded student to log in as (default: the first one)")
    parser.add_argument("--api", default="http://localhost:9050/api")
    parser.add_argument("--show", metavar="TRACE_ID", help="print one stored trace and exit")
    args = parser.parse_args()
    db = database()
    if args.show:
        trace = db.traces.find_one({"_id": args.show})
        if not trace:
            raise SystemExit("no such trace")
        show(trace)
        return 0

    sys.stdout = Tee(EVIDENCE / "trace_50.txt")
    student = Student(args.api, pick_student(db, args.email))
    print(f"Run at {time.strftime('%Y-%m-%d %H:%M:%S')}: {args.n} assistant requests as student {student.me['id']} "
          f"through {args.api}")
    student.chat("/new")  # start from an empty conversation
    ids, started = [], time.perf_counter()
    for i in range(args.n):
        question = QUESTIONS[i % len(QUESTIONS)]
        if i and i % len(QUESTIONS) == 0:
            student.chat("/new")  # keep the context from growing without bound over 50 requests
        status, body, meta = student.chat(question)
        trace_id = (body or {}).get("trace_id") if isinstance(body, dict) else None
        ids.append(trace_id or meta.get("trace_id"))
        print(f"[{i + 1:>2}/{args.n}] {status} {meta['ms']:>8.0f} ms  {question}")
    print(f"\nall {args.n} sent in {time.perf_counter() - started:.0f} s")

    time.sleep(1)
    traces = [t for t in db.traces.find({"_id": {"$in": [i for i in ids if i]}})]
    ok = [t for t in traces if t["status"] == "ok"]
    failed = [t for t in traces if t["status"] != "ok"]
    print(f"\n{len(traces)} traces found: {len(ok)} ok, {len(failed)} failed\n")
    if not traces:
        return 1

    total = sum(t["total_ms"] for t in traces)
    rows = []
    print(f"{'stage':<16}{'mean ms':>10}{'p50 ms':>10}{'p95 ms':>10}{'share':>9}")
    for stage in STAGES:
        values = [t["stages"].get(stage, 0.0) for t in traces]
        share = sum(values) / total if total else 0
        rows.append({"stage": stage, "mean_ms": statistics.mean(values), "p50_ms": pct(values, 0.5),
                     "p95_ms": pct(values, 0.95), "share": share})
        print(f"{stage:<16}{statistics.mean(values):>10.0f}{pct(values, 0.5):>10.0f}{pct(values, 0.95):>10.0f}{share:>8.1%}")
    totals = [t["total_ms"] for t in traces]
    print(f"{'TOTAL':<16}{statistics.mean(totals):>10.0f}{pct(totals, 0.5):>10.0f}{pct(totals, 0.95):>10.0f}")
    dominant = max(rows, key=lambda r: r["share"])
    print(f"\nDominant stage: {dominant['stage']} ({dominant['share']:.0%} of all request time).")

    print("\nOne successful trace (the median one):")
    if ok:
        show(sorted(ok, key=lambda t: t["total_ms"])[len(ok) // 2])
    print("\nFailed traces:" if failed else "\nNo failed traces in this run. To record one: quit Ollama, then "
          "run this script with --n 1 (and start Ollama again).")
    for t in failed[:3]:
        show(t)
    (EVIDENCE / "trace_50.json").write_text(json.dumps(
        {"n": args.n, "stages": rows, "dominant": dominant["stage"], "trace_ids": ids,
         "failed": [t["_id"] for t in failed]}, indent=2, default=str))
    print("\nSaved docs/lab2/evidence/trace_50.txt and trace_50.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
