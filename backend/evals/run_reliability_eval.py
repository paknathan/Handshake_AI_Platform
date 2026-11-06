"""
Part C tool-call reliability: 26 assistant turns, each run once WITHOUT and once WITH the repair path.

    cd backend && python -m evals.run_reliability_eval   # prints and writes docs/lab1/evidence/tool_call_reliability_eval.txt

A turn is "well-formed and correct" when every tool call it made was valid AND every tool the case
expects was called (an expected group is satisfied by any one of its tools). Otherwise it is classified:
  malformed_arguments, unknown_tool  - from agent.validate_call
  text_instead_of_tool               - jobs/events question answered with no tool call at all
  chain_lost                         - a multi-step case stopped before all its expected tools ran
Save/register cases run with a decline-everything approver so the database is never changed.
"""
import sys
import time
from collections import Counter

from assistant.agent import CHAIN_LOST, MALFORMED, TEXT_INSTEAD_OF_TOOL, UNKNOWN_TOOL, RunStats, run_assistant
from assistant.confirmation import reset_approver, use_approver
from evals.common import EVIDENCE_DIR, EVAL_STUDENT_ID, Tee, ensure_preferences, header

PREFS, JOBS, EVENTS, DETAILS, SAVE = (["get_student_preferences"], ["search_jobs"], ["search_events"],
                                      ["get_job_details"], ["save_job_or_event"])
# (message, expected tool groups, continues the previous case's conversation).
# A follow-up must come right after a JOBS case, otherwise the model may rightly search events instead.
CASES = [
    ("Find an internship in my city.", [PREFS, JOBS], False),
    ("Make it closer or higher paying.", [JOBS], True),
    ("Find a remote data science internship.", [JOBS], False),
    ("Find an event for computer science students next month.", [EVENTS], False),
    ("Find me a job at Google.", [JOBS], False),
    ("What are the details of job 12?", [DETAILS], False),
    ("Show me part-time jobs in Palo Alto.", [JOBS], False),
    ("Any on-campus jobs in Santa Clara paying over 60000?", [JOBS], False),
    ("Find full time jobs that need Python.", [JOBS], False),
    ("What events are coming up in San Jose?", [EVENTS], False),
    ("Find an info session for data science majors.", [EVENTS], False),
    ("What are my saved preferences?", [PREFS], False),
    ("Find events in my city.", [PREFS, EVENTS], False),
    ("Find me a job in my city that pays over 100000.", [PREFS, JOBS], False),
    ("Make it an internship instead.", [JOBS], True),
    ("Tell me about job 999999.", [DETAILS], False),
    ("Find internships with a deadline before 2026-11-15.", [JOBS], False),
    ("Find a job at Smith.", [JOBS], False),
    ("Save job 5 for me.", [SAVE], False),
    ("Register me for event 3.", [SAVE], False),
    ("Find a data analyst job.", [JOBS], False),
    ("Find an electrical engineering event next week.", [EVENTS], False),
    ("Show me jobs near me that use Python.", [PREFS, JOBS], False),
    ("Find me a quantum chef job.", [JOBS], False),
    ("Find a marketing internship in Santa Clara.", [JOBS], False),
    ("Hi, what can you help me with?", [], False),
]
MODES = [MALFORMED, UNKNOWN_TOOL, TEXT_INSTEAD_OF_TOOL, CHAIN_LOST]


def classify(stats: RunStats, expected: list) -> set:
    """Failure modes still present in the turn's final outcome (empty set = well-formed and correct)."""
    modes = {f["mode"] for f in stats.failures if not f["repaired"]}
    called = [c["name"] for c in stats.tool_calls if c["valid"]]
    if not modes:
        missing = [g for g in expected if not any(t in called for t in g)]
        if missing:
            modes.add(TEXT_INSTEAD_OF_TOOL if not called else CHAIN_LOST)
    return modes


def run_all(repair: bool) -> list[dict]:
    rows, conversation = [], []
    for i, (message, expected, continues) in enumerate(CASES, 1):
        if not continues:
            conversation = []
        print(f"\n--- turn {i}/{len(CASES)} (repair={'on' if repair else 'off'}): {message}")
        stats, t0 = RunStats(), time.perf_counter()
        token = use_approver(lambda name, args: False)
        try:
            reply = run_assistant(message, conversation, student_id=EVAL_STUDENT_ID, stats=stats, repair=repair)
        finally:
            reset_approver(token)
        modes = classify(stats, expected)
        print(f"ASSISTANT: {reply[:300]}\n=> {'OK' if not modes else 'FAILED: ' + ', '.join(sorted(modes))} "
              f"({time.perf_counter() - t0:.1f}s)")
        rows.append({"i": i, "message": message, "modes": modes, "stats": stats})
    return rows


out = Tee(EVIDENCE_DIR / "tool_call_reliability_eval.txt")
sys.stdout = out
print(header("Part C tool-call reliability"))
ensure_preferences()
before, after = run_all(repair=False), run_all(repair=True)

print("\n\n===== RESULTS =====")
for name, rows in (("BEFORE repair", before), ("AFTER repair", after)):
    calls = sum(len(r["stats"].tool_calls) for r in rows)
    valid = sum(r["stats"].valid_calls for r in rows)
    print(f"{name}: {len(rows)} turns, {calls} tool calls, {valid} valid, {calls - valid} invalid, "
          f"{sum(1 for r in rows if not r['modes'])} turns well-formed and correct, "
          f"repairs attempted: {sum(r['stats'].repairs_attempted for r in rows)}")

count = lambda rows, mode: Counter(m for r in rows for m in r["modes"])[mode]
example = lambda rows, mode: next((f"turn {r['i']}: \"{r['message']}\"" for r in rows if mode in r["modes"]), "-")
print("\n| Failure mode | Before repair | After repair | Example |\n|---|---|---|---|")
for label, mode in (("Malformed arguments", MALFORMED), ("Unknown tool name", UNKNOWN_TOOL),
                    ("Text where a call was required", TEXT_INSTEAD_OF_TOOL), ("Chain lost after two or more steps", CHAIN_LOST)):
    print(f"| {label} | {count(before, mode)} | {count(after, mode)} | {example(before, mode)} |")
print(f"| Well-formed and correct | {sum(1 for r in before if not r['modes'])} | {sum(1 for r in after if not r['modes'])} | all other turns |")
