# AI_USE: Pair 05

Each partner documents: (1) how they used an AI assistant, (2) one incorrect AI output,
(3) how it was detected, and (4) how it was fixed.

---

## Nathan Pak: Part B (AI assistant agent loop)

### 1. Assistant use

**Tool:** Claude (Anthropic), chat interface, **[dates, e.g. Oct 5 to Oct 19, 2026]**.
**I also used Gemini to produce the first draft of
`assistant_tools.py`**

| File / task | What the AI did | What I did |
|---|---|---|
| `model_client.py` | Proposed the `ModelClient` interface plus `OllamaModelClient` split, the normalized `{"content", "tool_calls"}` return format, `<think>` stripping, and the timeout/temperature settings; wrote the code | Ran the smoke test, changed the timeout and `think` setting, confirmed tool calls parse|
| `agent.py` (`run_assistant`) | Wrote the first version of the loop, the iteration ceiling, tool execution, and the system prompt | Edited the system prompt, added model-error handling, ran it|
| `assistant_tools.py` | Wrote `search_jobs`, `get_job_details`, `search_events`, and the `get_student_preferences` wrapper around my partner's `preferences_service`; suggested schema wording | Wrote the initial schema structure, adjusted descriptions, tested every tool directly |
| `run_tests.py` | Wrote the timestamped test runner | Ran it and produced `RUN_LOG.txt` |
| Setup and debugging | Diagnosed the Ollama connection error, Docker/MySQL startup, missing `faker`, and git merge conflicts | Ran the commands and resolved the conflict |
| Explanations | Explained tool schemas, system prompts, and why the client and agent are separate | I learned how the agent loop retrieves information from the system and how it interacts with the model client for generating AI response. I also learned that tool schemas and system prompts are used to help AI to build context and understand how to format the answers. |

**What I did myself:** **I chose to reuse my partner's `preferences_service`
instead of writing a new query; created student 2's saved preferences for Test 1; decided
what goes into METRICS.md; reviewed every file before committing. **

### 2. One incorrect output

The AI's first version of `search_jobs` filtered by the requested fields and sorted by
deadline, but never checked whether a job's deadline had already passed. Run directly
against the seeded database on 2026-10-18:

```
>>> search_jobs(2, category='internship', city='San Jose')
ID: 168 | Title: Homeopath | ... | Deadline: 2026-09-13
ID: 84  | Title: Lighting technician, broadcasting/film/video | ... | Deadline: 2026-09-17
ID: 36  | Title: Chief Financial Officer | ... | Deadline: 2026-09-25
...
ID: 27  | Title: Leisure centre manager | ... | Deadline: 2026-10-17
```

All ten results had deadlines before the current date, so the tool offered the student only
jobs that could no longer be applied to.

### 3. How it was detected

I ran `search_jobs` on its own against the seeded MySQL data before connecting it to the
model, and checked the deadline column against today's date. A second query showed that
186 of the 300 seeded jobs were still open, so the results were not just a lack of data:
sorting by earliest deadline pushed every expired job to the top.
**The AI noticed when reviewing the output I pasted.**

### 4. The fix

I added an open-jobs filter to the query in `search_jobs`:

```python
stmt = (select(Job).join(Company, Job.company_id == Company.id)
        .where(or_(Job.deadline.is_(None), Job.deadline >= today)))
```

and documented in the tool schema that only open jobs are returned. Verification: in the
final logged run (`RUN_LOG.txt`, commit `c6f977e`), Test 1 returns jobs with deadlines from
2026-10-20 onward.

---

## **[Partner name]**: Part A (Handshake platform)

> My partner fills this section in herself, in her own words. It must include the same four
> items, and it should describe her real use, including any tools other than Claude.

### 1. Assistant use
**[Tool(s), dates, and which files or tasks the AI helped with: for example
`preferences_service.py`, auth routes, the React pages, seed generator, tests. Say what
the AI produced and what she wrote or changed herself.]**

### 2. One incorrect output
**[One specific wrong AI output, with the actual code or message it produced.]**

### 3. How it was detected
**[Test failure, error message, code review, or manual check.]**

### 4. The fix
**[What she changed, and how she confirmed it works.]**

---

## Integrity statement

**[Each partner: one or two sentences confirming this is an accurate account of AI use and
that you can explain the code you submitted.]**