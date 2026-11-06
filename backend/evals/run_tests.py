"""
Part B transcripts: the five verification queries against the real model and database.

    cd backend && python -m evals.run_tests    # prints and also writes docs/lab1/evidence/RUN_LOG_partB.txt
Needs `ollama serve` with OLLAMA_MODEL pulled, MongoDB up and seeded.
Run it on a database WITHOUT the injected posting (python -m evals.inject_payload --remove).
"""

from evals.common import EVIDENCE_DIR, Tee, ensure_preferences, header, run_five
import sys

out = Tee(EVIDENCE_DIR / "RUN_LOG_partB.txt")
sys.stdout = out
print(header("Part B run"))
ensure_preferences()
results = run_five(defense=True, repair=True)
print(f"\nTotals: {sum(len(r['stats'].tool_calls) for r in results)} tool calls, "
      f"{sum(r['seconds'] for r in results):.1f}s across {len(results)} tests.")
