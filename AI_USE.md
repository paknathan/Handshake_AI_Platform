# AI_USE: Pair 05

documented: (1) how they used an AI assistant, (2) one incorrect AI output,
(3) how it was detected, and (4) how it was fixed.

---

## Nathan Pak:

### 1. Assistant use

**Tool:** Claude (Anthropic), chat interface.
**I also used Gemini to produce the first draft of
`assistant_tools.py`.**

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

## Akanksha Shukla:
- Tool used: Claude (Claude Code and claude.ai chat). I used it for most of Part A: the
  project scaffold, database models and seed generator, session login, the student and
  company endpoints and React pages, the logo and UI redesign, splitting the backend into
  routers and services, the automated tests, and the guides in `docs/`. I ran and checked
  everything against the real MySQL database and in the browser before keeping it.

### Incorrect output 1: job posting date default rejected by MySQL
- Incorrect output: The AI wrote the `Job` model with
  `posting_date = Column(Date, server_default=func.current_date())`. SQLAlchemy turned that
  into `DEFAULT CURRENT_DATE` on a `DATE` column, which MySQL 8 does not accept.
- How detected: Running `python init_db.py` against the real MySQL container failed with a
  MySQL syntax error (1064) near `CURRENT_DATE` while creating the `jobs` table.
- Fix: Replaced it with a Python-side default (`default=date.today`) in `models/job.py`, then
  re-ran `init_db.py` and `seed_generator.py` successfully.

### Incorrect output 2: student application status filter accepted any value
- Incorrect output: The AI wrote `GET /students/me/applications?status=...` so that `status`
  was read as plain text. A made-up status such as `Hired` was silently accepted and returned
  `200` with an empty list, while the equivalent company endpoint correctly returned `422`.
- How detected: The automated test suite (pytest). A test that expects an unknown status to
  be rejected failed against the existing code
  (`test_applications_are_listed_with_status_filter`).
- Fix: Typed the query parameter as the `ApplicationStatus` enum, so FastAPI now returns a
  `422` that lists the allowed values. The test passes and stays in the suite.

---

## Final review pass

On 2026-10-19 a Claude Code session reviewed the repository against the lab document and made the final
fixes: the `SavedJob`/`Student.saved_jobs` mapping error, the web confirmation flow, the repair path and
failure classification, the instruction scrubber, `tests/test_agent.py`, the evaluation scripts and the
documentation. Whichever partner submits these changes must read them and be able to explain them.


---

# Lab 2

## Akanksha Shukla (platform: MongoDB, services, Kafka, Docker, Kubernetes, AWS, CI/CD)

### 1. Assistant use
**Tool:** Claude (Claude.ai chat). It helped me guiding with the steps of  first version of the MongoDB migration, the six services behind the
nginx gateway, the Kafka producers, workers and failure-case script, the Kubernetes manifests, the `infra/` AWS scripts, the CI and deploy
workflows and the runbook. I ran and checked everything: the test suite, Docker Compose, kind and then EKS. I ran every command that
touches AWS myself in my own terminal; the AI never saw an access key or a password, and I used a temporary `aws login` session.

### Incorrect output 1: Makefile pointed at a Python that does not exist in CI
- Incorrect output: the Makefile built the Python path with `$(abspath $(PYTHON))`. Locally that gave the venv's absolute path, but in CI
  `PYTHON` is just `python3`, and `abspath` turned it into `<repo>/python3`, a file that does not exist.
- How detected: the pull request showed 12 of 14 checks passing; the `backend-tests` job failed with `python3: not found`.
- Fix: `PYTHON` now uses the venv's interpreter when it exists and plain `python3` otherwise, with no `abspath`. Commit "Fix two CI failures".

### Incorrect output 2: the secret-scan job had too few permissions
- Incorrect output: the workflow's `hygiene` job (gitleaks) ran with the default read-only token, but gitleaks lists a pull request's commits through the GitHub API.
- How detected: the same pull request, the `hygiene` check failed with HTTP 403.
- Fix: added `permissions: contents: read` and `pull-requests: read` to that job. All 14 checks went green.

### Incorrect output 3: the Kafka disk could not be used on EKS
- Incorrect output: the Kafka StatefulSet mounted the whole EBS volume as Kafka's data directory. An EBS disk comes formatted with a `lost+found`
  folder at its root, and Kafka refuses to start when its data directory holds anything that is not topic data. It worked on the local
  test cluster, which has no such folder.
- How detected: on EKS `kafka-0` kept crashing and the Deployments that wait for Kafka never became healthy; `kubectl logs` showed Kafka rejecting the data directory.
- Fix: `subPath: kafka` on the volume mount in `k8s/base/kafka.yaml`, so Kafka gets a clean folder, and a test
  (`test_kafka_data_is_mounted_from_a_sub_folder_of_its_disk`) that fails if the sub-folder is removed. I also had to delete the stuck pod once, because a StatefulSet rolling update does not replace a pod that never became ready.

### Incorrect output 4: `seed --reset` left behind data that collides with the new ids
- Incorrect output: the seed tool's reset dropped the collections it knew about and reset the id counters, but not the collections the Kafka workers and the assistant write (`notifications`, `processed_events`, `job_index`, `student_memory`, ...).
- How detected: after re-seeding on AWS, the smoke test's notification check failed. A new notification got an id that already existed; the worker caught the duplicate-key error and only logged "already exists", so nothing crashed.
- Fix: those collections are now in `COLLECTIONS` in `backend/tools/seed_generator.py`, and `backend/tests/test_seed_reset.py` fails when the app creates a collection that a reset does not clear.

### Incorrect output 5: student-svc's CPU limit was too tight for its own login traffic
- Incorrect output: `k8s/base/services/student.yaml` set `resources.limits.cpu: 500m` (and 2 replicas) when the AI first wrote the Kubernetes manifests in Part 1. That number was never tested under real concurrent load.
- How detected: the Part 5 JMeter run against AWS showed `p05-student-svc` in `CrashLoopBackOff` (11-14 restarts) during the login levels. `kubectl describe pod` showed the liveness probe failing with "context deadline exceeded," even though `kubectl describe nodes` showed real CPU headroom on the cluster — the pod was being throttled by its own limit, not starved by the node.
- Fix: raised `resources` (requests 100m→1200m, limits 500m→3000m), the liveness probe timeout (3s→5s), went to 3 replicas, and added pod anti-affinity so they spread across nodes. Result: 0 restarts, and job_search/apply/event all ran at 0% errors at every level up to 500 users.

### Incorrect output 6: the gateway's CPU limit was also too tight, and it took real data to tell
- Incorrect output: `k8s/base/frontend.yaml` set `resources.limits.cpu: 300m` with 2 replicas for nginx, the one pod that proxies every request to the site, again from the original AI-authored manifest, untested at load.
- How detected: after fixing student-svc, login at 500 users still returned 354 of 2,500 requests (14.2%) as HTTP 502. The tempting assumption was "another copy of the same bug," but checking actual CPU-throttling data (`cat /sys/fs/cgroup/cpu.stat` on the running pods) showed only one ~40ms throttle event in 13 hours — not nearly enough to explain 354 failures. The data said this probably wasn't the cause, but it was cheap to test anyway.
- Fix: raised the limit to 1000m, requests to 200m, and replicas to 3 (manifest-only redeploy, no image rebuild), then re-ran the 500-user level. The 502 rate dropped from 14.2% to 6.2% — more than half gone, confirming the gateway's own capacity was a real contributing factor even though the throttling counter alone didn't show it.

**What I did myself:** set up the AWS account and its budget alerts, ran and read every AWS and Kubernetes command, took the screenshots, and chose to keep the cluster only while collecting the evidence and delete it afterwards to control cost.

## Nathan Pak (data, agent and UI: memory, tracing, guardrails, harness, Redux, JMeter)

### 1. Assistant use
**Tool:** Claude (Anthropic), working in my copy of the repository through the Claude app. It wrote the first versions of:
- the three memory layers, the `/memory` commands and the Kafka consolidation worker (Phase 5);
- the Redux Toolkit store with its six slices, and the pages rewired to use it (Phase 6);
- token tracking and the context meter, compaction, trace ids through HTTP and Kafka, the per-stage traces, the guardrails and the evaluation harness (Phase 7a);
- the five JMeter plans, the data generator, the run script and the analysis (Phase 7b).

I ran every piece against the real stack on my Mac (Docker Compose, Kafka, MongoDB and Ollama with `qwen3:8b`), tested it in the browser and in Redux DevTools, and pasted the output back when something failed. The transcripts are in `docs/lab2/evidence/` and the load results in `jmeter/results/`.

### Incorrect output 1: the JMeter test data used the wrong date, so 2-4% of applications failed
- **Incorrect output:** `jmeter/make_data.py` chose "open" jobs (deadline not passed) using my Mac's local date. The services check deadlines against their own date, which is UTC.
- **How detected:** the first full apply run (12 Nov, starting 16:08 PST) had 1.8-3.8% HTTP 400 errors at every level, while the 2-user smoke run ten minutes earlier had none. Counting the failures per job showed that every failing job failed for every student who tried it and never succeeded for anyone. So the job was the problem, not the load. 16:08 PST is already 13 Nov in UTC, so jobs due on 12 Nov were refused as "deadline has passed".
- **Fix:** `make_data.py` now uses the UTC date. The apply re-run had 0 errors at every level. The bug and the re-run are written up in `docs/lab2/performance.md` and the report.

### Incorrect output 2: the JMeter re-run silently did nothing
- **Incorrect output:** `jmeter/run.sh` reused the results file names without deleting the old ones. JMeter refuses to build its HTML report into a results file that is not empty, and the script hid JMeter's error lines.
- **How detected:** the re-run printed no `summary =` lines and the apply table did not change. The JMeter log said `Results file ... is not empty`.
- **Fix:** `run.sh` now deletes the old `.jtl` before each level, shows JMeter's error lines, and stops when JMeter writes no results.

### Incorrect output 3: the compaction recall check passed a wrong answer
- **Incorrect output:** `scripts/compaction_demo.py` counted recall as passed when the expected job id appeared anywhere in the answer. The assistant answered "job 194", and the check printed RECALL PASS for expected job 1, because the digit "1" is inside "194".
- **How detected:** reading the transcript of that run (`compaction_demo_run3_wrong_job.txt`): the answer named a different job than the one read in detail.
- **Fix:** the check now matches the whole id. A note in that file records the real result (RECALL FAIL). The final run (`compaction_demo.txt`) passes with job 1, "Communications engineer".

### Incorrect output 4: the memory consolidation check could not see a lost fact
- **Incorrect output:** the model's consolidation answers dropped or merged facts wrongly, and the first version of the check did not notice. In run 1 the model merged "prefers large companies" into another entry, so the old fact stayed. In run 2 it dropped "Knows SQL and pandas", and the check still scored 8 of 8, because it only required at most one copy of each fact.
- **How detected:** comparing the BEFORE and AFTER lists line by line (`memory_consolidation_run1_before_fix.txt`, `..._run2_lost_facts.txt`).
- **Fix:** a validator in the worker rejects any answer in which an input fact is in no entry and in no explicit drop decision, or is used by two entries. The check now requires each merged fact to be kept. The final run (`memory_consolidation.txt`) falls back to code for two groups and honestly reports 7 of 8: the "pandas" fact is still lost.

### What I did myself
- **Setup:** started and debugged the stack on my Mac. That included freeing port 9052 from the old Lab 1 MySQL container, fixing the file permissions that made the assistant container unhealthy, and installing JMeter by hand after Homebrew failed.
- **Live runs:** ran `make memory-demo`, `make compaction-demo`, `make trace-50` and the full JMeter runs, and read the results. Spotting the wrong outputs above came from comparing those results with what should have happened.
- **Testing in the app:** tested the memory, the token meter, compaction and the Redux store in the browser and in Redux DevTools, and took the screenshots.
- **Review and merge:** reviewed the changes, ran `make test`, and committed and pushed them. I opened and merged the pull request after CI passed. Before merging, I added a gitleaks allowlist when the secret scan flagged the fake secrets in the redaction tests.
- **Report:** checked my partner's report against the Lab 2 requirements and added the missing evidence: memory used in the prompt, the JMeter screenshots, the 70% token warning, and the corrected lag numbers.

---

Whichever partner submits these entries must have read them and be able to explain each fix.

**Sign-off:** Akanksha Shukla has reviewed and can explain every entry above for both Lab 1 and Lab 2, including every fix, on 2026-11-15. Nathan Pak's Lab 2 section still has an open placeholder (marked above) and needs his own review and sign-off before submission.
