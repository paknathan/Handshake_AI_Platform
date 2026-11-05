# Lab 1 (kept for reference)

| Path | What it is |
|---|---|
| `LabPair-05_Lab1_Report.pdf` | The submitted Lab 1 report. Rebuild it with `python docs/lab1/report/build_report.py` (needs `reportlab` and `Pillow`) |
| `report/` | The report's build script, its screenshots (`images/`) and the saved API test output (`api_tests.txt`) |
| `screenshots/` | The assistant's Approve / Decline screens, referenced from `METRICS.md` |
| `evidence/` | The Part B/C transcripts written by `backend/evals/` (`injection_eval.txt`, `tool_call_reliability_eval.txt`, and `RUN_LOG_partB.txt` when run) and `prompt_injection.txt` |
| `git_commit_history.png` | The Lab 1 git-history screenshot |
| `lab1-part-c.docx` | The Part C write-up |

`README.md`, `METRICS.md`, `RUN_LOG.txt` and `AI_USE.md` stay at the repository root because the lab asks for them there.

## Old names in the Lab 1 documents

`AI_USE.md`, `RUN_LOG.txt` and the files in `evidence/` are records of what was true at the time, so they still use
Lab 1's file names. In Lab 2 the code was regrouped; the same files now live here:

| Lab 1 name | Now |
|---|---|
| `backend/agent.py` | `backend/assistant/agent.py` |
| `backend/assistant_tools.py` | `backend/assistant/tools.py` |
| `backend/confirmation.py` | `backend/assistant/confirmation.py` |
| `backend/model_client.py` | `backend/assistant/model_client.py` |
| `backend/config.py`, `db.py`, `exceptions.py` | `backend/core/config.py`, `core/db.py`, `core/exceptions.py` |
| `backend/dependencies.py` | `backend/routers/dependencies.py` |
| `backend/run_tests.py`, `run_injection_eval.py`, `run_reliability_eval.py`, `inject_payload.py`, `eval_common.py` | `backend/evals/run_tests.py`, `run_injection_eval.py`, `run_reliability_eval.py`, `inject_payload.py`, `common.py` (run with `python -m evals.<name>` from `backend/`) |
| `backend/seed_generator.py`, `init_db.py` | `backend/tools/seed_generator.py`, `init_db.py` (run with `python -m tools.<name>`) |
| root `injection_eval.txt`, `prompt_injection.txt`, `tool_call_reliability_eval.txt` | `docs/lab1/evidence/` |
| `docs/report/`, `docs/screenshots/` | `docs/lab1/report/`, `docs/lab1/screenshots/` |
| MySQL tables (SQLAlchemy models) | MongoDB collections (`backend/models/`) |
