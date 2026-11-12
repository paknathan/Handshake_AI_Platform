# Assistant memory (Lab 2, Part 3, 5 points)

## The three layers

| Layer | Collection | Holds | Lifetime | Written by |
|---|---|---|---|---|
| Instructions | `assistant_rules` | rules the assistant always follows (`_id` R1..R5, `text`, `active`, `order`) | permanent; seeded once, never overwritten | `memory.ensure_rules` |
| Learned memory | `student_memory` | one document per student: `entries` = `[{date, category, description}]`, rendered one per line as `ISO date \| category \| description`; `version`; `sources` (sessions already learned from); `consolidated_at` | across sessions | memory worker |
| Session | `conversations` | the current chat (messages, a pending confirmation, a hash of the login session) | discarded when the session ends | assistant-svc |

Categories: `preference`, `goal`, `skill`, `education`, `constraint`, `other`.
Every consolidation also writes an audit record to `memory_consolidations` (before, after, every decision, method, model, seconds).

Code: `backend/assistant/memory.py` (the layers, learning, consolidation), `backend/services/assistant_service.py`
(commands, session end, worker handlers), `backend/workers/registry.py` (the `memory` worker).

## How memory reaches the prompt

`memory.build_context()` adds two sections to the system prompt, before the conversation:

1. `INSTRUCTIONS (assistant_rules; always follow these)`: every active rule. For example R1 says never reveal another
   student's private data. R2 says always state a job's eligibility requirements, or say that none are listed.
2. `LEARNED MEMORY`: at most 12 entries, chosen by word overlap with the current message. Preferences, goals and
   constraints get a bonus because they shape almost every search, and newer entries win ties. They are wrapped in
   `<student_memory>` tags and labelled as data, not instructions. Any instruction-like line is replaced by the same
   scrubber used for tool results (Guardrail 5), and a fake closing tag is neutralised.

## Commands (answered without the model; not stored in the conversation)

| Command | Does |
|---|---|
| `/memory` | lists the learned entries, with the count and when they were last consolidated |
| `/memory rules` | lists the rules |
| `/memory consolidate` | publishes `p05.memory.consolidate`; the worker does the work |
| `/new` | ends the session: learns from it, then clears the conversation |

## Writing memory (Kafka, `p05-memory-worker`)

```
chat (new login or /new) ─► p05.memory.learn ─────────► learn_memory: model extracts ≤ 8 facts (JSON) ─► append
                                                          └─ ≥ 40 entries? ─► consolidate
/memory consolidate ──────► p05.memory.consolidate ───► consolidate_memory
```

- **Session end.** The conversation document stores a hash of the login session. When a chat request comes with a
  different session (the student logged in again), or the student types `/new`, the old conversation is discarded.
  The student's **own** messages are sent to `p05.memory.learn`. The assistant's replies and tool results are left out on
  purpose: they contain job and event text written by third parties, and that text must never become a "fact" about the
  student. (A test checks this.)
- **Learning** asks the model for JSON (Ollama's `format: json`). Entries that look like secrets (emails, long numbers,
  "password", "token") are refused. `append_entries` is idempotent per session id, so a redelivered event adds nothing.
- **Consolidation** (`memory.consolidate`):
  1. Code merges **exact duplicates** first (same category, same words ignoring case and punctuation), keeping the newest date.
  2. Each **category is sent to the model on its own**, with its share of a 28-entry budget. It returns
     `{"entries": [{"from": [ids], date, description}], "decisions": [...]}`. The prompt asks it to:
     - merge paraphrases;
     - resolve contradictions (the newer fact wins, and the old value is not mentioned);
     - combine only facts about the same subject;
     - put each input id in exactly one entry;
     - keep each description to one sentence under 200 characters.
     A small list is much easier for an 8B model than 58 lines at once, and an entry can never mix categories.
     *Limit:* a contradiction between two categories is not detected.
  3. The answer is **validated**, and every problem found goes back in one repair prompt:
     - each entry names valid source ids;
     - no input id is used by two entries (no fact stated twice);
     - no description is over 200 characters (no packed entries);
     - sources all come from one category;
     - each entry's date is one of its sources' dates;
     - the category stays within its cap.
     If the repaired answer also fails, only that category falls back to its newest entries. The audit record shows
     `method: model+fallback` and a `fallback` decision.
     If the model cannot be reached, the handler raises, so Kafka retries the message and then dead-letters it.
  4. The result is saved only if `version` has not changed meanwhile. If it changed, the consolidation starts again, so a
     fact learned during it is never lost.
  5. An audit record is written. Input ids that no output entry names are recorded as `dropped` by a code check.

### What the first real run showed (kept as evidence)

`docs/lab2/evidence/memory_consolidation_run1_before_fix.txt` is the first run: qwen3:8b with all 58 entries in one
prompt, under the first, looser validation. It reached 62 → 31 entries, but the model:
- kept a contradiction: "large companies with more than 10,000 employees" survived next to "now prefers startups";
- stated both "at most 10 hours" and "up to 20 hours" in one entry. The first version of the check wrongly passed this,
  because it accepted any entry that also contained the new value;
- repeated facts in several entries (December graduation, Spark, Docker, CPT, mentoring);
- packed unrelated facts into entries that our code then cut off at 200 characters;
- filed goals under `constraint`.

`docs/lab2/evidence/memory_consolidation_run2_lost_facts.txt` is the second run, with the per-category prompts. It
passed all 8 checks (62 → 23 entries in 119 s), but the code's `dropped` check showed that the model lost 10 real facts.
It logged "combine" decisions for some of them but never wrote the combined entry. The lost facts include: no car and
VTA light rail; no weekend work during finals; fintech; no sales roles. "pandas" also vanished from the skills entry,
and an early "at most one mention" duplicate check passed that with zero mentions. The model also filed the goal
"data analyst internship for summer 2027" as a duplicate of "become a data scientist", so that goal was lost too. No
code rule can catch that last one: it is a judgment error by the model.
**Fixed by:**
- a validation rule: every input must appear in an entry, or be named in a `drop` or `resolve_contradiction` decision;
- a duplicate check that requires exactly one surviving mention.

`docs/lab2/evidence/memory_consolidation_run3_validated.txt` is the third run, with every rule in place. The
validation now catches the model's mistakes and sends them back. Of 5 rejected answers, 3 were repaired:
- facts left out of every entry;
- one fact stated in two entries;
- too many entries.

Two categories (`preference`, `other`) were still wrong after the repair and fell back to their newest entries. That
fallback lost real facts: hybrid work, Santa Clara and Palo Alto, visa sponsorship, morning interviews.

The model also passed the "account for every fact" rule by declaring an explicit `drop` with a made-up reason: it
dropped "no car", "light rail" and "no weekends during finals" because "No relevant constraint found". It dropped
"pandas" from the skills entry again. 7/8 checks passed.

| Run | Setup | Checks | Entries | What went wrong |
|---|---|---|---|---|
| 1 | one prompt, loose validation | 7/8 (really 6/8) | 31 | contradiction kept, facts repeated, entries cut off |
| 2 | per-category prompts | 8/8 | 23 | 10 facts silently lost (claimed "combine", no entry) |
| 3 | + "account for every fact" rule | 7/8 | 23 | losses now visible: 2 categories fell back, 3 facts dropped with a made-up reason, pandas lost |

**Conclusion for the report.** Code can enforce the structural rules:
- the size cap;
- no fact stated twice;
- no fact silently lost;
- dates and categories.

The contradictions were resolved in every run after the first. What code cannot check is whether a merge or a drop
was *sensible*. qwen3:8b running on a CPU makes those judgment errors, and the validation turns hidden errors into
visible ones rather than fixing them.

Possible next steps (not done):
- a larger model;
- a fallback that keeps every fact when the cap allows;
- asking the student to confirm drops through `/memory`.

How each was detected and fixed (useful for the report and `AI_USE.md`):
- **Detected by:** the demo's checks, plus reading the before/after lists side by side.
- **Fixed by:**
  - the per-category prompts and the stricter validation above;
  - rejecting over-long entries instead of cutting them off;
  - a contradiction check that only accepts an old value when it is worded as a change ("moved from …").
- The worker image now also installs `requests` and `httpx`. Kafka's `max.poll.interval.ms` is 15 minutes, and the
  memory worker's health check allows a 10-minute-old heartbeat (Compose and Kubernetes), because one consolidation can
  take a few minutes on a CPU.

## The required demonstration

```bash
make up            # the stack, with p05-memory-worker
ollama serve       # qwen3:8b on the host
make seed          # if the database is empty
make memory-demo   # or: backend/venv/bin/python scripts/seed_memory.py --email <student email>
```

`scripts/seed_memory.py` writes 62 entries for one student:
- 4 deliberate contradictions: graduation May 2027 → December 2026; salary $60k → $85k; large companies → startups; 10 → 20 hours a week;
- 3 groups of exact duplicates (7 entries);
- 3 paraphrased pairs;
- 41 other facts.

It then publishes `p05.memory.consolidate` with `docker exec` into `p05-kafka`, waits for the worker, and prints the
before list, the after list and every decision. It checks:
- there are fewer than 40 entries;
- each duplicate group now appears in at most one entry;
- each contradiction keeps only the newer fact. The older value may survive only when it is worded as a change inside
  the new entry, for example "moved from May 2027 to December 2026".

The transcript goes to `docs/lab2/evidence/memory_consolidation.txt` and the full record to `.json`.

**For the report:** pick one decision from the transcript and explain it. The lab also asks for any case the model got
wrong. Look in the transcript for:
- a `FAIL` check;
- a `dropped` decision that removed a real fact;
- a paraphrased pair the model did not merge;
- a rejected answer that had to be repaired.

Keep the real transcript rather than re-running until it is perfect.

## Tests

`backend/tests/test_memory.py` (21 tests, scripted model, no Ollama) covers:
- rules and memory in the prompt, and relevance selection;
- injection scrubbing;
- every command;
- session end by new login and by `/new`, including that only the student's words reach the learner;
- secret filtering, and idempotent learning;
- automatic consolidation at 40 entries;
- duplicate merging, per-category prompts, rejection of a fact stated twice or an over-long entry, the repair prompt, the
  fallback, and an unreachable model raising so that Kafka retries.
