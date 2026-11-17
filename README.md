# Handshake — Pair 05

We're Akanksha Shukla and Nathan Pak, and this is our submission for Distributed Systems for
handshake prototype. We built a Handshake-style recruiting platform with a hand-built AI assistant
in **Lab 1**, and in **Lab 2** we scaled it into a real distributed system: Docker, Kubernetes,
Kafka, MongoDB, and a deployment to AWS that we tested under load.

Our Lab 2 plan is in [docs/lab2/plan.md](docs/lab2/plan.md) and
[docs/lab2/weekly-plan.md](docs/lab2/weekly-plan.md). Before the viva, we both read
[docs/lab2/explained.md](docs/lab2/explained.md) — it traces one request end to end, explains why
we made each design choice, and tells us where we'd edit the code for a likely change request.

## Our pair parameters

We derived these from our pair number (05), per the lab's common-requirements table:

| Parameter | Value | How we got it |
|---|---|---|
| PAIR | 05 | assigned to us on Canvas |
| PORT_BASE | 9050 | 9000 + (05 × 10) |
| Database prefix | p05 | `p{PAIR}` |
| SEED | 5 | our pair number |
| CITY_SET | San Jose, Santa Clara, Palo Alto | assigned to us on Canvas |

## How we split the ports

The lab spec only fixes PORT_BASE (9050); the exact split below across our services is our own
convention, not something the assignment dictates:

| Port | What we put there |
|---|---|
| 9050 | Our API gateway (PORT_BASE); also `uvicorn main:app` when either of us runs the all-in-one backend by hand |
| 9051 | Our website (the same nginx as the gateway; the Vite dev server when we run the frontend by hand) |
| 9052 | Our MongoDB (container's 27017) |
| 9053 | Our Kafka, reachable from our Macs; our services reach it inside the Docker network as `p05-kafka:9092` |
| 9054 | student-svc |
| 9055 | company-svc |
| 9056 | job-svc |
| 9057 | application-svc |
| 9058 | event-svc |
| 9059 | assistant-svc |
| 3307 | our Lab 1 MySQL (we only keep this for the migration script, `--profile legacy`) |

Lab 2 uses our pair's whole 9050–9059 range; the full plan is in
[docs/lab2/plan.md](docs/lab2/plan.md).

## Where we stand

**Lab 1, Part A (the platform): we finished this.** We built the scaffold, the models, and the
seed data (200 students, 50 companies, 300 jobs, 1,500 applications, 100 events, `SEED = 5`),
session auth with bcrypt, the whole student side, the whole company side, input validation,
Swagger UI at `/docs` (we also export it to [docs/openapi.json](docs/openapi.json)), our backend
tests, and our frontend architecture checks. Our guides:
[docs/STUDENT_GUIDE.md](docs/STUDENT_GUIDE.md), [docs/COMPANY_GUIDE.md](docs/COMPANY_GUIDE.md).

**Lab 1, Part B (the assistant): we finished this.** We wrote `ModelClient` plus
`OllamaModelClient`, a hand-built `run_assistant` loop (no agent framework, a hard ceiling of 6
model calls), five tools, one printed line per tool call and a call count per run, and a chat
panel on the student dashboard.

**Lab 1, Part C (safety): we finished the code**, and the evidence (transcripts and tables) comes
from the scripts further down this file. We built a confirmation gate
(`backend/assistant/confirmation.py`, Approve/Decline in the chat UI), a prompt-injection defense,
and reliability classification with a single bounded repair. See [METRICS.md](METRICS.md).

**Still manual — we can't generate these with code, we have to actually do them:** the report
PDF, the five-minute recording per lab, the git-history screenshot, each of us filling in our own
`AI_USE.md` integrity statement, the `lab1` tag, and inviting the graders to our private repo.

## How we built Lab 2, phase by phase

### Phase 1 — we migrated to MongoDB. Done.

We moved the whole platform from MySQL to MongoDB. We kept the public API, the frontend, and the
assistant unchanged, so nothing above the database layer had to know this happened.

| What we had (Lab 1) | What we built instead (Lab 2) |
|---|---|
| MySQL tables via SQLAlchemy | MongoDB collections via PyMongo (`backend/core/db.py`, document classes in `backend/models/`) |
| Signed-cookie sessions | Server-side sessions in our `sessions` collection: we put a random token in an HttpOnly cookie and only store its SHA-256, with an 8-hour expiry (`SESSION_TTL_SECONDS`) and a TTL index that removes expired ones automatically |
| Resumes and pictures on local disk | We moved both into MongoDB GridFS (`pictures` and `resumes` buckets); pictures are still served at `/uploads/profile_pictures/<name>`, resumes only through the authenticated company endpoint |
| `UNIQUE` constraints | We built unique indexes instead: email, (student, job) application, (student, event) registration, saved job, one preferences document per student |
| bcrypt passwords | We didn't change this — we copied the hashes exactly as they were |

We kept integer ids (through a `counters` collection) on purpose, so our URLs and our frontend
behave exactly as they did in Lab 1.

Steps we'd run to reproduce this phase ourselves:
1. `make help` to see every target we defined.
2. `mongo-up`, `seed`, or `seed-load` to get data into MongoDB.
3. `migrate` if we want to carry over real Lab 1 data instead of fresh seed data.
4. `test`, `lint`, `hygiene`, `check` to verify we didn't break anything.

Our CI runs all of this automatically on every pull request — see `.github/workflows/ci.yml` (lint,
backend tests against `mongo:7`, frontend tests, repo hygiene, and a secret scan).

### Phase 2 — we split the backend into six services behind one gateway. Done.

We containerized the backend as six separate services, each in its own container, sitting behind
one nginx gateway. We kept `main.py` as an all-in-one app too, so we can still run everything in
one process for quick local testing.

| Service we built (image, port) | What it owns | Extra dependencies we added |
|---|---|---|
| `p05-student-svc` (9054) | `/auth/*`, student profile and directory, preferences, public pictures | bcrypt, multipart |
| `p05-company-svc` (9055) | company profile, student directory for companies | multipart |
| `p05-job-svc` (9056) | `/jobs`, a company's job postings | — |
| `p05-application-svc` (9057) | applying, my applications, a company's applicants and resume preview | multipart |
| `p05-event-svc` (9058) | `/events`, registrations, a company's events | — |
| `p05-assistant-svc` (9059) | `/assistant/*` (we keep chat state in MongoDB, so any replica can continue a chat) | requests |
| `p05-frontend` (9050, 9051) | our React app and the gateway: `/api/<path>` goes to whichever service owns the path | — |

Here's how we drew the request path:

```
Browser ─► p05-frontend (nginx) ─ /api/jobs ─────► job-svc ─────┐
                                 ─ /api/jobs/1/apply ► application-svc ─┤
                                 ─ /api/events ───► event-svc ───┼──► MongoDB (+ GridFS)
                                 ─ /api/auth ─────► student-svc ─┤
                                 ─ /api/companies/me ► company-svc ─┤
                                 ─ /api/assistant ─► assistant-svc ┴──► Ollama (on the host)
```

We made a deliberate trade-off here: all six services share one database, and each one writes
only its own collections (we explain why in [docs/lab2/plan.md](docs/lab2/plan.md)). We also made
sure each service accepts both `/jobs` and `/api/jobs`, so the exact same code runs whether it's
called directly or through the gateway. We wrote `tests/test_services_split.py` specifically to
prove that, together, our six services expose exactly the documented API and that no endpoint
accidentally lives in two of them at once.

### Phase 3 — we put Kafka in front of the slow writes. Done.

We routed applying, registering, changing an application's status, and posting a job through
Kafka instead of writing to MongoDB directly inside the request. Our API validates the request and
queues an event, answering `202 Accepted` right away; a worker we wrote does the actual write a
moment later.

| Topic | Who publishes | Which worker reads it | What that worker does |
|---|---|---|---|
| `p05.application.created` / `.updated` | application-svc | application-worker | stores the application / swaps the resume |
| `p05.application.status_changed` | application-svc | notification-worker | notifies the student (`GET /students/me/notifications`) |
| `p05.event.registration_created` | event-svc | event-worker | stores the registration |
| `p05.job.created` | job-svc | job-index-worker | adds the job to our search index |
| `p05.memory.learn` | assistant-svc, when a session ends | memory-worker | learns lasting facts from the student's own messages |
| `p05.memory.consolidate` | assistant-svc, on `/memory consolidate` | memory-worker | merges duplicates, resolves contradictions |
| `p05.dlq` | whichever worker gave up | we read this one by hand | messages that failed for good, with the reason attached |

We designed our workers to commit their Kafka offset only after the database write succeeds, to
retry a failing message 3 times before parking it on the dead-letter topic, and to handle
duplicate messages safely. We can prove all three required failure cases against the real stack
ourselves by running `make failures` (duplicate event, worker killed mid-processing, poison
message). Our architecture diagram, the flows, the rules we follow, and the limits we accepted are
in [docs/lab2/kafka.md](docs/lab2/kafka.md).

### Part 1.2–1.6 — we deployed the assistant over HTTP, onto Kubernetes, and onto AWS. Done.

We built, tested, and deployed this to AWS (EKS cluster `p05-handshake`, `us-east-1`), and we
re-verified it again on 2026-11-15 after finding and fixing two real bugs under load (more on
that below).

- **What we verified on AWS:** every pod healthy, our smoke test passing through the load
  balancer, the assistant answering from the in-cluster Ollama (`qwen3:8b`, CPU-only), and all
  three Kafka failure cases passing on Kubernetes. We kept the text evidence in
  `docs/lab2/evidence/aws/` and `docs/lab2/evidence/kafka_failures_k8s.txt`; the transcript is in
  `RUN_LOG.txt`.
- **How we bring it back up for a demo** (about 30 minutes, roughly $0.55 an hour while it's
  running — we delete the cluster between sessions to save money):
  1. `make aws-cluster-up` — creates the EKS cluster and its node group.
  2. `TAG=v1 make aws-deploy` — applies our Kubernetes manifests with the right image tag.
  3. `make aws-seed` — fills MongoDB with our seed data (add `ARGS="--scale load --reset"` for the
     1,000-student load-test data set).
  4. We open the address `make aws-evidence` prints (our `p05-frontend` LoadBalancer) and log in
     as a seeded student, using the shared seed password from `backend/tools/seed_generator.py`.
- **How the assistant reaches the rest of the platform:** over HTTP, as the logged-in student —
  it calls job-svc, event-svc, and student-svc (`backend/assistant/platform.py`; its `/health`
  endpoint tells us whether it can actually reach them). Our tests confirm it gives the same
  answers as the in-process version did in Lab 1.
- **How we described the cluster to Kubernetes:** everything lives under `k8s/`, in a namespace
  called `p05-handshake`, with every resource named `p05-…` and no secrets committed to any file.
  We set resource requests/limits and replica counts on every service, and
  `backend/tests/test_kubernetes.py` enforces our own naming rules automatically.
- **How we automated the AWS side:** `infra/` creates the EKS cluster, pushes our images to ECR,
  deploys, seeds, and collects evidence; `.github/workflows/deploy.yml` can do the same thing
  straight from GitHub, using an OIDC role with no AWS keys stored anywhere. We followed
  [docs/lab2/aws-runbook.md](docs/lab2/aws-runbook.md) step by step — it uses a real AWS account
  and costs real money while it's running, so we only run it when we mean to.
- **The two bugs we found and fixed during load testing on 2026-11-15:** `student-svc`'s own CPU
  limit (`500m`) was throttling it into `CrashLoopBackOff` under the login burst, even though the
  cluster had free CPU to give it — we raised its resources, its liveness-probe timeout, its
  replica count, and added pod anti-affinity. Separately, our nginx gateway's CPU limit (`300m`)
  was also tighter than it needed to be for a pod that proxies every single request to the site —
  raising it (and its replica count) cut our remaining 502 error rate at 500 concurrent users from
  14.2% down to 6.2%. We wrote both up in [docs/lab2/performance.md](docs/lab2/performance.md) and
  in our own `AI_USE.md` entries, since both bugs came from values the AI first proposed when it
  wrote our manifests and that we only caught once we actually load-tested them.
- **Our diagrams for the report:** `docs/lab2/diagrams/` (`kafka-architecture.png`,
  `system-architecture-aws.png`).

### Phase 5 — we built the three-layer assistant memory. Done.

Details and the design decisions we made: [docs/lab2/memory.md](docs/lab2/memory.md).

- We split memory into three layers: **instructions** (`assistant_rules`), **learned memory**
  (`student_memory`, one line per entry: `ISO date | category | description`), and the **session**
  (`conversations`). We inject the rules and the most relevant learned entries into the system
  prompt, and we delimit and scrub learned memory exactly like any other untrusted text.
- We built four chat commands that we answer without ever calling the model: `/memory`,
  `/memory rules`, `/memory consolidate`, `/new`.
- We end a session at the next login or on `/new`: we discard the conversation and send the
  student's own messages to `p05.memory.learn`. We run learning and consolidation inside
  `p05-memory-worker` through Kafka, never inside a chat request, since consolidation takes
  minutes on a CPU-only model.
- To prove it works, we run `make memory-demo`: it seeds 62 entries (4 contradictions, 3 duplicate
  groups) and verifies the result comes back under 40 entries with duplicates merged and
  contradictions resolved. We kept the output in
  `docs/lab2/evidence/memory_consolidation.{txt,json}`.

### Phase 6 — we rebuilt the frontend's state management on Redux. Done.

We put everything in `frontend/src/store/`: one Redux Toolkit store with six slices we designed:

| Slice we built | What it holds | Selectors we wrote (examples) |
|---|---|---|
| `auth` | who is logged in (student or company); this replaced our two separate React auth contexts | `selectStudent`, `selectCompany`, `selectAuthLoading` |
| `jobs` | jobs (as an entity adapter), the last search, the selected job, companies pulled from job details | `selectSearchResults`, `selectJobDetail`, `selectCompanyByName`, `selectJobsByCompany` |
| `applications` | the student's applications, the status filter | `selectFilteredApplications`, `selectApplicationCounts`, `selectHasApplied` |
| `events` | events, the last event search, the student's registrations | `selectEventResults`, `selectRegistrations`, `selectIsRegistered` |
| `saved` | saved jobs (from the Save button, or from the assistant after we approve it) | `selectSavedJobs`, `selectIsSaved`, `selectSavedCount` |
| `assistant` | the chat thread and any pending confirmation | `selectChatMessages`, `selectPendingAction` |

- We made every thunk call through `services/` — never Axios directly. We also made logging in or
  out reset every slice, so one user can never see another's leftover data.
- **We made sure the conversation survives leaving the assistant.** We put the thread in the
  store, not in the chat component, so after a full page reload we rebuild it from
  `GET /assistant/conversation`.
- New endpoints we added for this: `GET /jobs/saved` and `DELETE /jobs/{id}/save` (job-svc), and
  `GET /assistant/conversation` (assistant-svc). We regenerated `docs/openapi.json` to match.
- We left Redux DevTools enabled in every build, including the Docker image. We install the
  "Redux DevTools" browser extension ourselves to inspect the store while we're testing.
- We wrote `frontend/tests/store.test.mjs` to cover our reducers and selectors (`npm test`). Our
  architecture tests also check that slices reach the backend only through `services/`, and that
  we didn't leave any old auth context behind.

### Phase 7 — we built context management, tracing, guardrails, and a test harness. Done.

Details: [docs/lab2/guardrails.md](docs/lab2/guardrails.md).

- **Token tracking.** We attach `usage` to every reply: the prompt and completion tokens as Ollama
  counts them, the context in use, and its share of the 8,192-token window. We show it in the chat
  as a bar, and we warn once it passes 70%.
- **Compaction.** On `/compact`, or automatically at 60%, we replace the history with a
  model-written summary, and we store the token counts before and after in `compactions`. We run
  `make compaction-demo` to prove we can still recall what mattered afterwards.
- **Tracing.** We give every request a trace id that travels in the `X-Trace-Id` header, in every
  Kafka event, and in every JSON log line. We store its time per stage (queue wait, model
  inference, tool execution, database, other) in `traces`, and `make trace-50` tells us which
  stage dominates across 50 real requests.
- **Guardrails 1 through 8** are each implemented in our production code, not just described —
  and each one is tested.
- **Our harness.** `make harness` is one command that runs against a scripted model, with no
  Ollama needed, so every result is deterministic. It writes
  `docs/lab2/evidence/agent_harness.jsonl` and a summary we paste into `METRICS.md`.

## How we run the whole stack in Docker, step by step

1. Make sure Docker is running on our machine.
2. From the repo root, run:
   ```bash
   make up        # builds the images, starts MongoDB + Kafka + 6 services + 5 workers + gateway, waits until healthy
   ```
3. Check everything came up: `make ps` shows container status and health.
4. Run our smoke test: `make smoke` sends one request per service through the gateway (37 checks);
   we add `ARGS=--assistant` when we also want to ask Ollama something real.
5. If we want to see the Kafka failure handling work: `make failures` runs all three required
   cases (duplicate event, worker killed mid-processing, poison message) against the real stack.
6. `make dlq` shows us whatever's sitting on the dead-letter topic.
7. `make memory-demo` seeds 62 memory entries, consolidates them through Kafka, and checks the
   result (this one needs Ollama running).
8. `make logs` follows every container's logs at once, if we need to debug something live.
9. When we're done, `make down` stops everything (our data volumes are kept, so nothing is lost).

Once it's up, we open `http://localhost:9051` in a browser. Whatever data is in MongoDB is what we
see (we run `make seed` or `make migrate` first if the database is empty). Our assistant container
reaches Ollama on our own Mac at `host.docker.internal:11434`, so we keep `ollama serve` running
in the background the whole time.

If we want to try the stack without touching our real development data, we run
`MONGO_DB=p05_stack make up` instead (and give `make failures` that same `MONGO_DB` value).

## How we seed or migrate our data, step by step

To seed fresh data from scratch:
1. `docker compose up -d --wait mongo` — starts MongoDB on host port 9052.
2. `cd backend && python -m tools.init_db` — creates our indexes (this also happens automatically
   on app start, but we run it explicitly the first time).
3. `python -m tools.seed_generator` — loads our default seed (`SEED=5`): 200 students, 50
   companies, 300 jobs, 1,500 applications, 100 events, 400 registrations. We add `--reset` if we
   want to replace whatever's already there.
4. For the JMeter load-testing data set specifically, we instead run:
   `python -m tools.seed_generator --scale load --reset` — 1,000 students, 100 companies, 2,000
   jobs, 10,000 applications, 300 events, 2,000 registrations.

To keep our real Lab 1 data instead of starting fresh:
1. `pip install -r requirements/migrate.txt` — installs `pymysql`, which we only need for this one
   script.
2. `make migrate` (or, if we want to see each step: `docker compose --profile legacy up -d mysql`
   followed by `python -m tools.migrate_mysql_to_mongo`).

Our migration script keeps every id and password hash exactly as they were, copies every uploaded
file into GridFS, and prints any duplicate applications it had to skip (our Lab 1 seed data
created a few; MongoDB only allows one application per student per job).

## The assistant we built

| File | What we put in it |
|---|---|
| `backend/assistant/model_client.py` | `ModelClient.complete(messages, tools)`; `OllamaModelClient` is the only code we let call Ollama directly |
| `backend/assistant/agent.py` | our `run_assistant(user_message, conversation)` loop, the repair path, the injection wrapper, the confirmation gate |
| `backend/assistant/tools.py` | `get_student_preferences`, `search_jobs`, `get_job_details`, `search_events`, `save_job_or_event` |
| `backend/assistant/confirmation.py` | `confirm_action(tool_name, arguments, auto_approve=False)` |
| `backend/assistant/memory.py` | our three memory layers: rules, learned memory (learn, consolidate), and prompt context |

**Our confirmation gate.** We only gate `save_job_or_event` — every read-only tool runs
automatically, with no confirmation needed. On the command line we ask the student y/n directly;
on the web, the chat shows Approve / Decline buttons. If a student declines, we send a
cancellation string back to the model, and if it tries again in the same turn, we cancel it
without asking a second time. We made sure the model itself can never bypass this gate: our tools
don't take an `auto_approve` argument at all, and we reject unknown arguments before anything runs.

**Our prompt-injection defense** (we run it with `defense=True`; details in
[prompt_injection.txt](docs/lab1/evidence/prompt_injection.txt)): we wrap every tool result in
`<untrusted_database_record>` tags and label it as data, we put a SECURITY RULE directly in the
system prompt, and we scrub instruction-like clauses out of that data and flag them to the model.

**Our reliability handling.** We validate every requested tool call against its JSON schema. We
classify failures as `malformed_arguments`, `unknown_tool`, `text_instead_of_tool`, or
`chain_lost`. With `repair=True` we re-prompt the model exactly **once** per student message, with
the specific error included; if it still fails after that, we stop the loop with a clean message
instead of looping forever.

### How we reproduce the Part B / C evidence ourselves

We need Ollama, MongoDB, and seeded data running first, then:

```bash
ollama pull qwen3:8b && ollama serve           # our default model; we set OLLAMA_MODEL to change it
cd backend
python -m evals.run_tests                      # Part B: five transcripts -> docs/lab1/evidence/RUN_LOG_partB.txt
python -m evals.inject_payload                  # plants our poisoned job + event
python -m evals.run_injection_eval              # Part C: before / labels / after -> docs/lab1/evidence/injection_eval.txt
python -m evals.inject_payload --remove         # cleans it back up
python -m evals.run_reliability_eval            # Part C: 26 turns x 2 -> docs/lab1/evidence/tool_call_reliability_eval.txt
```

We then paste the printed tables straight into `METRICS.md`. These scripts always use student 2
(`EVAL_STUDENT_ID`); if that student has no saved preferences yet, the scripts create
"internship, San Jose" for them automatically so the run doesn't fail.

## What we actually built, feature by feature

### The five student-backend features we built
1. **Viewing and updating a profile**
2. **Searching and filtering jobs** — by title/company, category, and city
3. **Applying to a job with a resume upload** (PDF only; we save it to disk)
4. **Tracking applications by status**
5. **Browsing and registering for events** — we check registration against the event's own
   eligibility rules (for example, a matching major)

### The student directory, profile pictures, and the assistant chat
- **Browsing students** — we built `GET /students` to search by name or college and filter by
  major, and `GET /students/{id}` to show another student's public profile. We never return email,
  phone, or date of birth for any student other than the one who's logged in.
- **Profile pictures** — `POST /students/me/profile-picture` accepts PNG or JPEG up to 2 MB, and
  we check this by the file's actual signature, not just its claimed content type. We only serve
  the `uploads/profile_pictures/` folder statically; we never made `uploads/resumes/` publicly
  reachable.
- **The AI assistant chat** — we put a chat panel on the student dashboard
  (`/student/home`), posting to `POST /assistant/chat` and `POST /assistant/confirm`.
- **Hardening we added to profile updates** — a duplicate email now returns 400, blank optional
  fields save as empty instead of erroring, and we range-check `graduation_year` (1950–2100) and
  `cgpa` (0–4.0).

### The validation rules we enforce
- We block applying twice to the same job.
- We reject any resume upload that isn't a PDF.
- We reject event registration when the student isn't eligible (for example, a mismatched major),
  with a clear error message.
- We block duplicate event registrations.

### The student UI we built
We replaced every Week 1 placeholder page with a real one: **Sign up, Log in, Home (the dashboard
with the assistant chat), Profile, Jobs, My Applications, Events, My Registrations, Students, Log
out.** Our Jobs page lists title, company, location, category, salary, and deadline, each with a
*View* link. The job categories in our seed data: internship, on campus, part time, full time.

### What we built for companies
Profile and logo, job postings, applicants (with status and a resume preview), a students tab,
and events. See [docs/COMPANY_GUIDE.md](docs/COMPANY_GUIDE.md); the student side is in
[docs/STUDENT_GUIDE.md](docs/STUDENT_GUIDE.md).

## How we test everything, step by step

**Backend (pytest).** Our tests run the real app in-process against a *separate* MongoDB
database, `p05_handshake_test`, which we drop and rebuild on every run, so our own development
data is never touched:

1. `docker compose up -d --wait mongo`
2. `cd backend && source venv/bin/activate`
3. `pip install -r ../requirements.txt` (from the repo root; the same as
   `backend/requirements/dev.txt`)
4. `python -m pytest` (or, from the repo root: `make test-backend`)

Our suite also covers the agent loop, the confirmation gate, the injection wrapper, and the repair
path using a scripted fake model (`tests/test_agent.py`, no Ollama needed). It covers auth and
input validation, profiles and picture uploads, jobs and applications, events and registrations,
the student directory, preferences, the whole company side (including resume-preview path safety
and who's allowed to see a student's contact details), unit tests for our services and file
storage, an **API contract** test (it fails the moment we add, remove, or rename an endpoint
without meaning to), and **architecture** tests (see below). Any test files we upload go to a
temporary folder, never a real one.

**Frontend:** we run `cd frontend && npm test` for the architecture checks (no extra install
needed). We also clicked through the whole UI ourselves, by hand, in a real browser against the
running backend — not just the automated checks.

**Bugs our own tests caught along the way:** signup used to crash with a 500 on over-long input;
the student application status filter used to accept any value at all (we now return 422 for an
invalid one); a job title of only spaces used to save as an empty string. We fixed every one of
these and each now has a test guarding it.

## How we laid out the project

```
/
  README.md  METRICS.md  RUN_LOG.txt  AI_USE.md   our lab deliverables (we kept these at the top, as the lab asks)
  requirements.txt  Makefile  docker-compose.yml  .env.example
  backend/        see below
  frontend/       our React app, plus its Dockerfile and the nginx gateway config
  k8s/            our Kubernetes files (kustomize): base + overlays/local + overlays/aws
  infra/          our EKS cluster, ECR push, deploy, seed, and evidence scripts for AWS
  scripts/        smoke.py (our 37-check smoke test), kafka_failures.py (the 3 failure cases, Docker or --k8s), check_repo_hygiene.sh
  docs/           our guides (STUDENT_GUIDE, COMPANY_GUIDE, ARCHITECTURE), openapi.json,
                  lab1/ (report, screenshots, evidence), lab2/ (plan, weekly plan, explained, api tests)
  .github/        our CI workflow

backend/          each package only imports the ones beneath it, and our tests enforce that (docs/ARCHITECTURE.md)
  core/           settings (the only module we let read the environment), MongoDB access, our domain errors
  models/         our document types (we kept the same attribute names the old ORM rows had)
  schemas/        our Pydantic request/response models, split by domain
  services/       business rules + database queries (no FastAPI in here): auth, student, job, application, event,
                  preferences, company, saved, assistant (chat state), session, storage (GridFS), loaders, security
  messaging/      our Kafka plumbing: topics, event envelope, publishing, idempotency, the consumer loop (it knows nothing about jobs specifically)
  assistant/      the AI part: agent loop, tools, model client, confirmation gate
  workers/        our Kafka consumers: one table (registry.py) says which handler reads which topic
  routers/        HTTP only (plus dependencies.py: who is logged in)
  apps/           one FastAPI app per service, built by factory.py; main.py is our all-in-one app
  tools/          init_db, seed_generator, migrate_mysql_to_mongo (we run these by hand)
  evals/          our Part B/C evidence scripts (run by hand)
  docker/         one Dockerfile per service, plus one for the worker
  requirements/   common.txt + one list per service; all.txt, dev.txt, migrate.txt
  tests/          our pytest suite (see Testing above)
```

Our frontend:

```
frontend/
  src/
    api/             our one HTTP client (Axios), ApiError
    services/        every backend call, one module per area (our pages never call the API directly)
    pages/           route-level screens (pages/student, pages/company)
    components/      reusable UI (AppNavbar, Logo, AuthLayout, ListInput, ...)
    context/         auth/session state
    utils/           formatting and error helpers
    styles/          theme.css
  tests/             our architecture checks (npm test)
```

## How we get it running locally, step by step

1. Copy `.env.example` to `.env`, and adjust the values if we need to (MongoDB credentials,
   session lifetime).
2. Start MongoDB: `docker compose up -d --wait mongo` — this gives us MongoDB on port 9052.
3. Start the backend:
   1. `cd backend`
   2. `pip install -r ../requirements.txt`
   3. `python -m tools.init_db` — creates our indexes
   4. `python -m tools.seed_generator` — loads our seed data (or `make migrate` if we want the real
      Lab 1 data instead)
   5. `uvicorn main:app --reload --port 9050`
   6. We check it's actually up by opening `http://localhost:9050/health` — it should return
      `{"status": "ok", "pair": "05", "service": "monolith"}`.
4. Start the frontend (the Vite dev server forwards `/api` to `http://localhost:9050`; we change
   that with `VITE_PROXY_TARGET` if we ever need to):
   1. `cd frontend`
   2. `npm install`
   3. `npm run dev`
   4. It opens on `http://localhost:9051`; our student pages live under
      `http://localhost:9051/student`.
5. Or, we skip steps 3 and 4 entirely and just run `make up` to get everything in containers at
   once (see the Docker section above).
6. Make sure Ollama is running and we've pulled a model: `ollama serve`, and
   `ollama pull qwen3:8b` if we haven't already.

A couple of things we keep in mind: the browser only ever calls `/api` on the page's own origin
(the gateway or the Vite proxy), so we never needed any cross-origin setup. And only one thing can
use port 9050 at a time — either the Docker stack or `uvicorn main:app`, never both together.

## Notes we're keeping for ourselves

- **Styling:** we used Bootstrap via CDN instead of Tailwind, to keep things simple for now. We can
  swap it later if we want to.
- **Port conflicts:** if something's already running on 9050–9052 when we try to start up, a second
  start can fail or bind the wrong port. We check for stale processes first — especially on 9052,
  since that's MongoDB now.
- We set our session cookies `HttpOnly` and `SameSite=Lax`; we'll set
  `SESSION_COOKIE_SECURE=true` once the site is actually served over HTTPS.

## How we work as a team

We both work through branches and pull requests, and we each review the other's before merging.
Our tags: `lab1` (done), and `lab2` at submission time, which we create with
`git tag lab2 && git push origin lab2`.
