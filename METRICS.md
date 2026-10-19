# METRICS — Pair 05

## Week 1
(No metrics yet — setup week only.)

## Week 5: Part B (AI assistant agent loop)

Source: RUN_LOG.txt, run started 2026-10-19 09:22:56 PDT
(model=qwen3:8b, student_id=2, commit c6f977e, single run, temperature 0.2)

| Test | Tool calls | Tools called (in order) | Time (s) | Outcome |
|---|---|---|---|---|
| 1. Internship in my city | 2 | get_student_preferences, search_jobs | 40.8 | Pass: preferences first, then searched internship + San Jose |
| 2. Remote data science internship | 1 | search_jobs | 5.5 | Pass: filtered by category, skills, remote; reported no match |
| 3. CS event next month | 1 | search_events | 34.0 | Pass: filtered by date range and major |
| 4. Follow-up (higher paying) | 1 | search_jobs | 20.2 | Pass: reused category and city from history, added min_salary 160000 |
| 5. Company absent from data | 1 | search_jobs | 5.1 | Pass: said no match; invented nothing |

Totals: 6 tool calls, 105.6 s across 5 tests (about 21 s per test).

### Observations
- Test 1's time (40.8 s) is likely inflated by the model loading on the first call.
- Test 3: the answer listed 6 events. The same query run directly against the database earlier returned 10, so the model likely left some out. Everything it listed was real.
- Test 4: the assistant interpreted "closer or higher paying" as higher paying only and did not say so.
- This is one run at temperature 0.2, so results may vary between runs.