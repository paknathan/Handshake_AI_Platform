# Lab 2 Plan: Scaling Handshake (Pair 05)

Due **Mon 2026-11-16** · 40 points · builds on Lab 1 (tag `lab1`) · plan written 2026-11-03 (13 days)

## 0. Derived configuration (must appear in README and report)

| Parameter | Value |
|---|---|
| PAIR | 05 |
| PORT_BASE | 9050 (9000 + 05 × 10) |
| Resource prefix (DB, Kafka, images, K8s, ECR) | `p05` |
| SEED | 5 (every generator and `random_state`) |
| CITY_SET | San Jose, Santa Clara, Palo Alto |
| K8s namespace | `p05-handshake` |

**Port plan.** PORT_BASE gives exactly ten host ports, 9050–9059, so none can be wasted:

| Port | Use | Port | Use |
|---|---|---|---|
| 9050 | API gateway (nginx) | 9055 | company-svc |
| 9051 | frontend | 9056 | job-svc |
| 9052 | MongoDB | 9057 | application-svc |
| 9053 | Kafka (external listener) | 9058 | event-svc |
| 9054 | student-svc | 9059 | assistant-svc |

Workers publish no ports. Ollama stays on 11434 (host process locally, a pod on AWS).

## 1. What Lab 1 gives us, and what that changes

Lab 1 is a **single FastAPI monolith** (MySQL via SQLAlchemy, Context-based React state). Its layering (`routers/ → services/ → models/`) is clean, so the lab is mostly **regrouping and re-plumbing, not a rewrite**. Gaps the plan must close:

| Finding in the Lab 1 code | Why it breaks in Lab 2 | Fix |
|---|---|---|
| One backend; lab wants 6 service Dockerfiles | Part 1.1 | Split into 6 services over a shared library (§3) |
| Resumes and pictures are written to `backend/uploads/` on local disk | Several pods and services cannot share a pod's disk | Store files in MongoDB **GridFS** (no EFS or S3 IAM needed) |
| Assistant conversation and pending confirmation live in **process memory** (`assistant_service.py`) | Breaks with more than one replica or on restart | Move to the `conversations` collection |
| Session auth is a signed cookie with the shared secret | Must work across services, with expiry in Mongo | Opaque session id in cookie, `sessions` collection with TTL index; shared auth dependency |
| `docker-compose.yml` has `changeme` passwords inline | Lab bans credentials in committed manifests | `${VAR}` from `.env` (ignored), K8s Secrets created at deploy time |
| Frontend calls `http://localhost:9050` directly | Needs one entry point in cluster | Same-origin `/api` via nginx gateway (Vite proxy in dev) |
| Local Python is 3.14 | Images and CI should match | Pin `python:3.12-slim` everywhere, develop in a 3.12 venv |
| The repo exists twice (`~/Documents/handshake-lab-p05` and `~/Documents/Agentic AI lab/handshake-lab-p05`), same HEAD | Easy to commit to the wrong one | **Pick one** and delete or archive the other (Phase 0) |

## 2. Key design decisions (recommended defaults, change early or not at all)

1. **Migrate to Mongo first, split into services second.** Doing the data migration inside the monolith keeps the existing 15-file pytest suite as a regression net, and avoids two people rewriting the same files at once.
2. **Shared database, owned collections.** All services use one MongoDB database `p05_handshake`. Each service writes only its own collections and may read the others through the shared repository library. This is a deliberate trade-off to document in the report.
3. **Assistant tools call platform services over HTTP** (`p05-job-svc`, `p05-event-svc`, `p05-student-svc`), forwarding the user's session. That demonstrates in-cluster service discovery (Part 1.2/1.3), and enforces Guardrail 3 because the downstream service re-checks authorization.
4. **Kafka: single-broker KRaft** (`apache/kafka`) as a StatefulSet. It is simpler than Strimzi and the same image runs in Compose. Client: `confluent-kafka` (manual offset commit). Topic names carry the prefix, e.g. `p05.application.created`.
5. **Async application and registration writes.** The API validates, generates the id up front, publishes, and returns `202`. The worker persists idempotently. This makes the three failure demos meaningful. The UI polls My Applications.
6. **Redux Toolkit** for the frontend state. Conversation is persisted server-side, so leaving and returning restores the thread.
7. **Ollama on AWS runs as a pod** with a small model on a CPU node, since GPU nodes are costly. This is a risk; confirm with the instructor (§9).

## 3. Target architecture

```
Browser ─► nginx gateway/frontend (LoadBalancer :80 on AWS, 9050/9051 local)
              ├─ /auth, /students, /preferences ─► p05-student-svc
              ├─ /companies/*                   ─► p05-company-svc
              ├─ /jobs (GET), /companies/me/jobs─► p05-job-svc
              ├─ /jobs/{id}/apply, applications ─► p05-application-svc
              ├─ /events, /events/{id}/register ─► p05-event-svc
              └─ /assistant/*                   ─► p05-assistant-svc ─HTTP─► job/event/student svc
                                                          │ └─► Ollama (qwen3)
 APIs ──publish──► Kafka (p05.*) ──► application-worker, notification-worker,
                                     event-worker, job-index-worker, memory-consolidation-worker
                                     (+ p05.dlq for poison messages)
 All services/workers ─► MongoDB (+GridFS)
```

Deployables (8 images): `p05-student`, `p05-company`, `p05-job`, `p05-application`, `p05-event`, `p05-assistant`, `p05-worker` (one image, `WORKER=` env selects consumer), `p05-frontend` (nginx + built Vite app). Each has its own `requirements.txt` (only what it needs) and a `/health` check.

Route split (from `docs/openapi.json`): student-svc gets `/auth/*`, `/students/*`, `/students/me/preferences`, saved items. company-svc gets `/companies/me/{profile,students,applications status,events}`. job-svc gets `/jobs`, `/companies/me/jobs`. application-svc gets `/jobs/{id}/apply`, `/students/me/applications`, and company applicant views. event-svc gets `/events*`, registrations. assistant-svc gets `/assistant/*`. The gateway routes by path, so the frontend sees no change beyond the base URL. Resolve the few overlapping prefixes (e.g. `/companies/me/...`) with explicit nginx `location` blocks.

Repo layout. The first draft of this plan used `services/` and `shared/`; the built structure is below
(see `docs/ARCHITECTURE.md`). Items marked *planned* do not exist yet.

```
backend/{core,models,schemas,services,assistant,routers,apps,tools,evals,docker,requirements,tests}/
backend/workers/         # planned: Kafka consumers (one image, WORKER= selects which)
frontend/{Dockerfile,nginx.conf.template}, frontend/src/store/   # store/ planned (Redux)
k8s/base/ + k8s/overlays/{local,aws}/                            # planned (kustomize)
infra/{eksctl-cluster.yaml, ecr.sh, deploy.sh, ...}; restore steps in docs/lab2/aws-runbook.md
jmeter/{login,job_search,apply,event,assistant}.jmx + data/ + results/   # planned
backend/evals/ (agent harness: cases, run, mock model)           # harness planned; Part B/C scripts exist
scripts/{smoke.py, check_repo_hygiene.sh}                        # exist; seed_memory.py and trace_50.py planned
.github/workflows/ci.yml                                         # exists; deploy.yml planned
Makefile, requirements.txt
```

## 4. CI/CD (required deliverable, built early, not at the end)

Everything CI runs is also a `make` target, so local and CI behaviour match.

**`ci.yml`** on every PR and push to `main`:

| Job | What it does |
|---|---|
| `lint` | `ruff` on Python; `hadolint` on every Dockerfile |
| `backend-tests` | Python 3.12, `mongo:7` service container, `pytest` for all services and shared lib (Kafka mocked at the client boundary) |
| `frontend` | `npm ci`, `npm test` (architecture checks plus reducer and selector tests), `vite build` |
| `agent-harness` | `make harness` with the deterministic mock model; uploads `agent_harness.jsonl` as an artifact; fails on any case failure |
| `docker-build` | Matrix over the 8 images with buildx cache; no push on PRs |
| `k8s-validate` | `kustomize build` then `kubeconform` for both overlays; fails if a `Secret` with real data is committed |
| `compose-smoke` | `docker compose up -d --wait`, `scripts/smoke.py` through the gateway (login, job search, apply, register), then tear down and dump logs on failure |
| `hygiene` | `gitleaks`; `scripts/check_repo_hygiene.sh` fails if `venv/`, `node_modules/`, `__pycache__/`, `.env`, or key files are tracked (a lab rule) |

**`deploy.yml`** (CD) runs on tag `v*` or manual `workflow_dispatch`, never on every push, to control AWS cost:

1. Build all images, tag `p05-<svc>:<git-sha>` and `:<version>`, and push to ECR (one repo per image, `p05-` prefix).
2. `kustomize edit set image` in `overlays/aws`, then `kubectl apply -k`, then `kubectl rollout status` for every Deployment.
3. Run `scripts/smoke.py` against the LoadBalancer URL, and upload the output as evidence. Rollback is `kubectl rollout undo`.
4. Uses a GitHub **Environment** (`aws`) with a required reviewer, and secrets stored in GitHub only.

**Working agreement that doubles as Git-history evidence:** feature branch per task, PR into `main`, the *other* partner reviews and merges, branch protection requires CI green. This produces the "regular commits by both partners" the rubric wants, and each partner reads the other's code before the viva.

**AWS credentials (decided: our own AWS account).** The deploy job authenticates with **GitHub OIDC**: an IAM OIDC provider for `token.actions.githubusercontent.com` plus an IAM role (`p05-github-deploy`) trusted only for this repo and the `aws` Environment. No access keys are stored in GitHub or Git. The role gets ECR push and EKS access. `make aws-push aws-deploy` runs the same steps locally as a fallback.

**Account setup (Phase 0):**
- Account owner enables MFA on the root user, then stops using root.
- Set a **billing alarm** (AWS Budgets, e.g. alert at $25 and $50) so a forgotten cluster is noticed.
- Create an **IAM user for the partner** with their own console sign-in, MFA and access key (stored in `aws configure`, never in the repo). `eksctl` creates CloudFormation stacks and IAM roles, so a narrow EKS/ECR/EC2/IAM-read policy is **not enough** to create the cluster. For a two-person lab account, attach `AdministratorAccess` to both IAM users, and the owner does day-to-day work as an IAM user rather than root.
- Pick one region (e.g. `us-west-2`) and use it for ECR, EKS and the CI role.

## 5. Workstreams and ownership

| | Partner A (Platform) | Partner B (Data / Agent / UI) |
|---|---|---|
| Owns | CI/CD, service split, Dockerfiles, Compose, K8s, ECR/EKS, Kafka infra, producers, workers, failure demos, restore runbook | Mongo migration, GridFS, sessions, 3-layer memory, consolidation consumer, token tracking, compaction, tracing, guardrails, harness, Redux |
| Shared | JMeter (A: CRUD plans, B: assistant plan), report, recording, README, `AI_USE.md`, `METRICS.md`, `RUN_LOG.txt` | |

Rule: both partners must be able to explain and modify any file at the viva, so Phase 7 includes a mutual walkthrough.

## 6. Phases, tasks, and acceptance criteria

### Phase 0: Setup and decisions (Nov 3–4)
- Choose the canonical repo copy; `git checkout -b lab2`; create `Makefile`; add `.github/workflows/ci.yml` running the **existing** lint and tests first, so CI is green from day one.
- Install: `eksctl`, `jmeter` (needs Java), `kubeconform`, `kustomize`, `hadolint`. `docker`, `kubectl`, `aws`, `node`, `ollama` are already present.
- Confirm AWS access (account type, region, quota for the EKS and node group, ECR). **Create the EKS cluster early** (Nov 5) so quota and permission problems surface now.
- Send the instructor questions in §9.
- **Done when:** CI green on `main`, AWS identity confirmed with `aws sts get-caller-identity`, decisions recorded here.

### Phase 1: MongoDB migration inside the monolith (Nov 4–8) · B · Part 3a, 4 pts
- Add Mongo to Compose (`p05_mongo`, port 9052); `shared/db.py` with `pymongo`.
- Collections: `students` (profile + bcrypt hash), `preferences`, `sessions` (TTL index on `expires_at`), `companies`, `jobs`, `applications` (unique `student_id`+`job_id`), `resumes` (GridFS + metadata), `events`, `registrations` (unique `student_id`+`event_id`), `saved_items`, `activity_log`, plus later `assistant_rules`, `student_memory`, `conversations`, `processed_events`, `traces`.
- Replace `models/` and SQLAlchemy queries with repository modules; keep `services/` rules and `routers/` untouched where possible.
- `scripts/migrate_mysql_to_mongo.py` (reads the Lab 1 MySQL, writes Mongo) **and** the seed generator retargeted at Mongo with SEED=5. Keep Lab 1 counts (200 students / 50 companies / 300 jobs / 1,500 applications / 100 events) and add a `--scale load` profile for JMeter (e.g. 1,000 students, 2,000 jobs, 10,000 applications) with a known test password CSV for 500 logins.
- Port `conftest.py` to Mongo; the existing suite must pass unchanged in behaviour.
- **Done when:** the full pytest suite and the UI work on Mongo; passwords verify with bcrypt; an expired session is rejected.

### Phase 2: Split into services, Dockerize, Compose (Nov 8–10) · A leads, B pairs · Part 1.1–1.2, 6 pts
- Create the six service apps over `shared/`; one `Dockerfile` each (multi-stage, non-root, `HEALTHCHECK`, only needed deps); `frontend` image with nginx gateway config.
- Compose: networks, `depends_on` with health conditions, env from `.env`, images and containers named `p05-*`.
- Move conversation and pending-confirmation state to Mongo; switch assistant tools to HTTP calls with timeouts.
- README commands to build, start, inspect and stop; demonstrate frontend→backend, backend→DB, assistant→platform services.
- **Done when:** `make up && make smoke` passes from a clean clone; screenshots taken (`docker compose ps`, health checks). **Milestone M1 (Nov 10).**

### Phase 3: Kafka async flows and failure cases (Nov 9–12) · A · Part 2, 8 pts
- Kafka in Compose, then K8s. Topics `p05.application.created`, `.updated`, `.status_changed`, `p05.event.registration_created`, `p05.job.created`, `p05.dlq`, `p05.memory.consolidate`.
- `shared/kafka_lib`: producer with key and `trace_id` header; consumer with `enable.auto.commit=false`, manual commit after the DB write, bounded retries (3, backoff), DLQ publish.
- Producers and consumers per the lab table: Application API → application-worker; Company or Application API → notification-worker; Event API → event-worker; Job API → job-index-worker (text index plus normalized search doc).
- **Three failure cases, each logged in `RUN_LOG.txt` with commands and output:**
  1. Same event published twice with the same key → `processed_events` unique `event_id` makes the consumer idempotent → count shows one document.
  2. Kill the worker mid-processing → restart → because the offset is committed only after the DB write, the event is reprocessed (at-least-once) and the idempotent write absorbs it; state clearly whether anything was lost.
  3. Poison message → 3 retries → `p05.dlq` → following messages still processed.
- Architecture diagram for the report (Mermaid or draw.io, exported to PNG).
- **Done when:** all five flows work end to end and the three failures are reproduced from a script.

### Phase 4: Kubernetes manifests, ECR, EKS (Nov 10–12) · A · Part 1.3–1.6 + AWS
- `k8s/base`: Namespace `p05-handshake`; for every service a Deployment (replicas ≥ 2 for the APIs, requests and limits), Service, ConfigMap; Secrets only as `*.example.yaml` templates, real ones created by `kubectl create secret` from environment (never committed). StatefulSets with PVCs for Mongo and Kafka (needs the EBS CSI add-on on EKS), and an Ollama Deployment with a PVC for the model. Names all `p05-*`. Optional HPA on the APIs.
- `overlays/local` (Docker Desktop or kind, optional) and `overlays/aws` (ECR image refs, LoadBalancer Service for the gateway).
- `infra/`: `eksctl` cluster file, ECR create script, `restore.md`, plus `make aws-up` and `make aws-down` (scale node group to 0 or delete cluster; keep manifests, seed scripts and evidence).
- Push images through CI/CD (§4). Capture: ECR repos and images, EKS cluster, `kubectl get ns/pods/svc -n p05-handshake`, LB URL, and one end-to-end request with request and response (login, job search, apply, status in Kafka). Hide keys in every screenshot.
- **Done when:** all pods Running and Ready on EKS; end-to-end request works through the LB.
- **Restore rehearsal:** tear down and bring back from cold with `make aws-up`; time it and record in `docs/lab2/aws-runbook.md` (restore steps) (the viva requires this).

### Phase 5: Three-layer memory and consolidation (Nov 9–12) · B · Part 3b, 5 pts
- Collections `assistant_rules`, `student_memory` (`{student_id, date ISO, category, description}`), `conversations`.
- Prompt builder injects rules → relevant memory → conversation; memory text is delimited as untrusted data (Guardrail 5). Implement `/memory` in chat (list the student's memory) and write new learned entries after turns.
- Consolidation runs as the `memory-consolidation-worker` Kafka consumer: deterministic pre-pass for exact duplicates, LLM for contradictions (latest date wins unless stated otherwise), never blocks the chat request.
- `scripts/seed_memory.py`: ≥ 60 entries with ≥ 3 deliberate contradictions and ≥ 3 duplicates. Trigger consolidation; show before and after; assert **< 40** entries, duplicates merged, contradictions resolved.
- Report one decision explained, **including a case the model got wrong** (keep the real transcript).

### Phase 6: Redux integration (Nov 8–11) · B · Part 4, 4 pts
- Redux Toolkit store with slices: `auth` (student and company session), `jobs` (jobs and companies), `applications`, `events` (events and registrations), `saved`, `assistant` (conversation).
- Replace `StudentAuthContext` and `CompanyAuthContext`; services stay the only API callers; selectors for derived data (e.g. applications by status).
- `assistant` slice rehydrates from `GET /assistant/conversation`, so leaving the page and returning keeps the thread.
- Reducer and selector tests under the existing `node --test` setup. Redux DevTools screenshots for at least `auth` and `assistant` (conversation).

### Phase 7a: Context management, tracing, guardrails, harness (Nov 10–13) · B · Part 6, 3 pts
- **Token tracking:** set `num_ctx` explicitly; record Ollama `prompt_eval_count` and `eval_count` after every call; show tokens used and context % in the chat UI; warn above 70%.
- **Compaction:** above a threshold (propose 60%) summarize preferences, jobs, companies, events, applications and the current request; replace stored history with the summary; `/compact` command; log tokens before and after; prove recall afterwards (ask about an early detail).
- **Tracing:** generate `trace_id` per assistant request, carry it in logs (JSON), Kafka headers and tool calls; store per-stage timings (queue wait, model inference, DB, tool execution) in `traces`; capture one successful and one failed trace; `scripts/trace_50.py` sends 50 requests and reports which stage dominates.
- **Guardrails** (Lab 1 already has parts of 1, 2, 4, 5, 7; verify and fill gaps): G1 allowlist, G2 JSON schema (reject extras), G3 authz plus ownership (new, via downstream service), G4 confirmation for state changes (gate any new write tool such as apply), G5 injection delimiting, G6 secret and privacy redaction (new `shared/redaction.py`, applied to responses and logs), G7 timeouts, max iterations, one retry, G8 clean no-match answers.
- **Harness** (`make harness`, one command): deterministic mock model driving the **production** agent, guardrail and tool modules. Cases: read-only search; accepted write; declined write; malformed args; unknown tool; no-match; history follow-up; injection before and after defense; iteration ceiling or timeout; one recovery retry. Write `agent_harness.jsonl` (input, messages, tools and args, results, answer, guardrail outcome, retries, counts, time) and a summary in `METRICS.md` (pass or fail counts, reliability before and after repair, one blocked injection, one declined confirmation, one repaired call, one bounded stop). Keep real-Ollama transcripts too.

### Phase 7b: JMeter performance (Nov 11–13) · shared · Part 5, 5 pts
- Plans: login, job search, application submission (via Kafka), event search or registration at **100/200/300/400/500** users; assistant chat at **5/10/20/50**. Use CSV data sets, non-GUI mode (`jmeter -n -t … -l … -e -o …`), `Summary Report` plus `.jtl` kept in `jmeter/results/`.
- Record average response time, throughput, error rate at each level; assistant p50/p95/p99 and error rate. Graph average response time vs concurrency.
- Analysis: expected first bottlenecks are bcrypt CPU on login, worker lag on application submission, and a single Ollama instance serializing model inference (queueing) for the assistant. Prove it with trace stage timings and consumer lag, not guesses. Optionally run the assistant test once with the mock model to separate queueing from inference.
- Run the full matrix against local Compose (fast iteration, stable); run a smaller confirmation against the AWS endpoint.

### Phase 8: Evidence, report, recording, tag (Nov 13–15)
- Update `README.md` (run locally, run harness, access AWS), `requirements.txt`, `METRICS.md`, `RUN_LOG.txt`, `AI_USE.md` (each partner's assistant use plus one real wrong output, how it was detected, the fix).
- `LabPair-05_Lab2_Report.pdf`: architecture, cloud deployment, Kafka flows and failures, Mongo schema, memory and consolidation, Redux state, performance graphs, assistant load analysis, token compaction, one end-to-end trace, guardrail results, harness matrix and output, blocked-injection, declined-confirmation, repaired-call and bounded-stop evidence.
- Five-minute recording with both partners running the system.
- Final AWS verification, then **scale down** (keep manifests, data scripts, evidence). Tag `lab2` and push; both partners' commits visible; screenshot of git history.
- **Nov 15–16 buffer.** Do not start new features after Nov 13.

## 7. Rubric coverage map

| Part (pts) | Where | Evidence |
|---|---|---|
| 1 Docker/K8s (11) | Phases 2, 4 | 6 Dockerfiles (4), Compose (2), manifests (3), in-cluster comms (1), ECR/EKS (1) |
| 2 Kafka (8) | Phase 3 | Deployment (1), async flows (2), diagram (2), 3 failures and fixes (3) |
| 3 Mongo and memory (9) | Phases 1, 5 | Migration and security (4), injection and `/memory` (2), consolidation (3) |
| 4 Redux (4) | Phase 6 | Slices (2), actions and selectors (1), DevTools (1) |
| 5 JMeter (5) | Phase 7b | Plan (1), CRUD tests (2), assistant tests and analysis (2) |
| 6 Context, guardrails, observability (3) | Phase 7a | Tokens (1), compaction and recall (1), traces, guardrails, harness (1) |

## 8. Cost control and restore (viva safety)

- EKS control plane plus nodes bill hourly. After verification, scale the node group to 0 (or delete the cluster); keep ECR images (cheap), manifests, `eksctl` file, seed scripts and evidence.
- Everything stateful is rebuilt from code: `make aws-up` creates the cluster, applies manifests, runs the Mongo seed (SEED=5), the memory seed and the model pull. Rehearse it at least once, and once more the day before the demo.
- Ollama model weights live on a PVC or are pulled by an init container; time the pull.

## 9. Risks and open questions

| # | Risk or question | Plan |
|---|---|---|
| 1 | **AWS account: decided, own account** (owner plus a partner IAM user). Still confirm with the instructor that this is acceptable, and whether an EKS cluster is "assigned". New accounts may also have low vCPU quotas | Create the cluster by Nov 5; request a quota increase early if needed |
| 2 | **Ollama in the cluster** is slow on CPU; qwen3:8b may not fit small nodes | Ask the instructor (GPU node, smaller model such as qwen3:4b, or another approved setup); size nodes (≥ 16 GB RAM) accordingly |
| 3 | Real microservice split vs single codebase with 6 entrypoints | Recommended: real split over `shared/`; fall back to entrypoints only if Phase 2 slips past Nov 10 |
| 4 | Two copies of the repo | Choose one in Phase 0 |
| 5 | Partner's GitHub handle needed for PR reviews, branch protection and the repo invite | Add before Phase 0 ends |
| 6 | Python 3.14 locally vs 3.12 in images | Use a 3.12 venv; CI uses 3.12 |
| 7 | Demo-time restore failing costs AWS credit | §8 rehearsal |
| 8 | Scope is large for 13 days | Milestones M1 (Nov 10: Compose stack on Mongo), M2 (Nov 12: EKS with Kafka), feature freeze Nov 13 |

## 10. Calendar at a glance

| Dates | A (Platform) | B (Data / Agent / UI) |
|---|---|---|
| Nov 3–4 | Phase 0: CI skeleton, tools, AWS check | Phase 0: repo choice, Mongo design |
| Nov 4–8 | EKS cluster, Kafka and Mongo in Compose, JMeter baseline on Lab 1 | Phase 1: Mongo migration |
| Nov 8–10 | Phase 2: split, Dockerfiles, Compose (**M1**) | Pair on Phase 2; start Redux |
| Nov 9–12 | Phase 3: Kafka flows and failures | Phase 5 memory and consolidation; Phase 6 Redux |
| Nov 10–12 | Phase 4: K8s, ECR, EKS via CD (**M2**) | Phase 7a tokens, compaction, tracing, guardrails, harness |
| Nov 11–13 | Phase 7b JMeter runs (shared) | Phase 7b assistant plan and trace_50 |
| Nov 13–15 | Phase 8: report, recording, walkthrough, AWS verify and scale down, tag `lab2` | same |
| Nov 16 | Submit | |

---

## Appendix A: Audit against Handshake_Lab2.pdf (4 Nov)

Every requirement in the PDF was checked against this plan. Items 1–14 were **missing or too vague** in the first draft and are now binding parts of the plan.

### A.1 Gaps found and fixed

| # | Gap | Fix (where it applies) |
|---|---|---|
| 1 | `application.updated` had no trigger defined | Published when a student withdraws an application or replaces the resume (application-svc). Same worker, idempotent update. (Phase 3) |
| 2 | Spec says `conversations` is "current conversation only; discarded or compacted at session end", but Redux needs the thread to survive leaving the page | Thread persists **while the session lives**. On logout or session expiry, a `conversation.ended` event makes the memory worker either discard it or compact it and extract learned entries into `student_memory`. (Phases 5, 6) |
| 3 | `assistant_rules` contents not specified | Seed at least: never reveal another student's private information; always state eligibility requirements when describing a job or event. Add harness and real-Ollama tests that prove both. (Phase 5) |
| 4 | Spec requires `trace_id` to propagate through **Kafka events**, but the assistant did not publish any | Every assistant turn publishes a `p05.memory.consolidate` or `conversation.ended` event carrying `trace_id` in the headers, and any write the assistant makes (save, apply) reuses the same `trace_id` on its Kafka event. (Phase 7a) |
| 5 | Real Ollama verification transcripts for the new guardrails | Besides the harness, run real qwen3 transcripts for Guardrails 1–8 and append them to `RUN_LOG.txt`. The harness supplements them and does not replace them. (Phase 7a) |
| 6 | Screenshot list incomplete | See A.2 |
| 7 | Root `requirements.txt` is required in the submission | Keep per-service files for images **and** add a root `requirements.txt` for local runs, scripts, harness and JMeter helpers. (Phase 8) |
| 8 | `SEED = 5` must apply to **every** generator | Also applies to the Mongo seed, the load-test data and CSV, `seed_memory.py` and any `random_state`. README and report state the seed counts (Lab 1 counts plus the load profile). (Phases 1, 5, 7b) |
| 9 | Git evidence and repo setup | Confirm the repo is **private**, graders are invited, `lab2` tag is pushed, and add a Lab 2 git-history screenshot showing both partners. (Phase 8) |
| 10 | Report checklist asks for "API tests" | Keep per-service OpenAPI exports plus a saved set of curl or pytest API calls through the gateway (`docs/lab2/api-tests.md`). (Phase 2) |
| 11 | `p05` naming must be visible on **all** resources | Name the ECR repos `p05-*`, the EKS cluster `p05-handshake`, the node group `p05-ng`, plus Deployments, Services, ConfigMaps, Secrets, PVCs and containers. Screenshots must show these names. |
| 12 | JMeter report must explain bottlenecks **at each level** | Analysis table with one row per concurrency level (100–500, and 5/10/20/50) naming what saturated and the evidence. Compare CRUD endpoints with the assistant endpoint on queueing, model inference, DB work and worker capacity. (Phase 7b) |
| 13 | Viva: both partners must explain **and modify** code | Phase 8 rehearsal: each partner picks 3 random files from the other's work and explains them; each makes one small live change, runs CI and redeploys. |
| 14 | Recording: both partners run the system and explain code the grader selects | Rehearse the five-minute script (stack up, one flow per service, Kafka flow, memory, harness). Both partners speak and run commands. |

### A.2 Screenshot and evidence checklist (blank each box when captured)

Hide keys, passwords and tokens in every image.

- [ ] ECR repositories and pushed images (names show `p05-`, tags show version)
- [ ] EKS cluster `p05-handshake`
- [ ] Namespace `p05-handshake`
- [ ] `kubectl get pods -n p05-handshake` (all Running, Ready)
- [ ] `kubectl get svc,deploy,hpa -n p05-handshake` (names show `p05-`)
- [ ] LoadBalancer or Ingress endpoint in browser or curl
- [ ] One end-to-end request and response (login, job search, view, or apply) through the AWS endpoint
- [ ] Kafka message flows: topics list, a published event, the consumer output, the DB result
- [ ] The three Kafka failure demos (duplicate, worker kill, poison and DLQ)
- [ ] MongoDB collections and a sample document (no password hashes shown)
- [ ] Memory before and after consolidation (60+ entries to under 40)
- [ ] Redux DevTools for at least two slices, including `assistant` (conversation)
- [ ] Assistant UI showing tokens used, context %, and a 70% warning
- [ ] Compaction before and after token counts, plus the recall test
- [ ] One successful and one failed trace with per-stage timing
- [ ] Agentic safety tests: blocked injection, declined confirmation, repaired malformed call, bounded stop (real Ollama and harness)
- [ ] JMeter result screenshots and the response-time vs concurrency graph
- [ ] `docker compose ps` with healthy services
- [ ] Git history showing both partners

### A.3 Requirement-by-requirement traceability

**Common requirements**

| PDF requirement | Covered in |
|---|---|
| Derived PAIR, PORT_BASE, prefix, SEED, CITY_SET reported in README and report | §0; Phase 8 |
| Private repo, tags `lab1` and `lab2`, regular commits by both | §4 working agreement; A.1 #9; Phase 8 |
| `RUN_LOG.txt` and `METRICS.md` for each lab | Phases 3, 7a, 7b, 8 |
| `AI_USE.md`: each partner, one incorrect output, detection, fix | Phase 8 |
| Five-minute recording, both partners run system and explain code | Phase 8; A.1 #14 |
| No venv, `node_modules`, `__pycache__`, secrets, API keys committed | §4 `hygiene` job |

**Part 1: Docker and Kubernetes (11)**

| PDF requirement | Covered in |
|---|---|
| 1.1 Dockerfile per Student, Company, Job, Application, Event, AI Assistant; only required deps; correct start; port; health check; `p05` names | §3; Phase 2 |
| 1.2 Compose with services, networks, ports, env, DB connection, dependencies; shows frontend→backend, backend→DB, assistant→platform; README commands to build, start, inspect, stop | Phase 2 |
| 1.3 Manifests for every service: Deployments, Services, ConfigMaps, Secrets; namespace `p05…`; `p05` names; service discovery; replicas and limits; no secrets in manifests | Phase 4; §4 `k8s-validate` |
| 1.4 ECR and EKS: build, tag, secure auth, push; cluster; namespace and manifests; pods healthy | Phase 4; §4 `deploy.yml` |
| 1.5 LoadBalancer or Ingress; env and secrets by proper mechanism; one end-to-end request with request and response | Phase 4 |
| 1.6 Evidence screenshots with `p05` naming, kubectl output, how services communicate and scale, secrets hidden | A.1 #11; A.2; report section |
| AWS demo and viva: full deployment verified beforehand, pause or scale down allowed, restore and demo, both partners explain and modify | §8; Phase 4 restore rehearsal; A.1 #13 |

**Part 2: Kafka (8)**

| PDF requirement | Covered in |
|---|---|
| Kafka inside the cluster | Phase 3, Phase 4 |
| All four topic rows (producers and consumers as in the lab table) | Phase 3; A.1 #1 |
| Architecture diagram in the report | Phase 3 |
| Failure 1: duplicate with same key, idempotent consumer, no duplicate in DB | Phase 3 |
| Failure 2: kill worker mid-processing, restart, lost or reprocessed, commit offset after DB write | Phase 3 |
| Failure 3: poison message, bounded retries, dead-letter topic, pipeline continues | Phase 3 |
| Each failure documented in `RUN_LOG.txt` | Phase 3 |

**Part 3: MongoDB and memory (9)**

| PDF requirement | Covered in |
|---|---|
| Migrate accounts, profiles, preferences, sessions, companies, jobs, applications, resumes or metadata, events, registrations, saved items, activity logs | Phase 1 collection list |
| Keep bcrypt and secure sessions with expiry | Phase 1 (TTL index; expired session rejected) |
| `assistant_rules` | Phase 5; A.1 #3 |
| `student_memory`: one entry per line, ISO date, category, description | Phase 5 |
| `conversations`: current conversation only, discarded or compacted at end | Phase 5; A.1 #2 |
| Inject memory into prompt; `/memory` command | Phase 5 |
| Consolidation as a Kafka consumer, not blocking the request | Phase 5 |
| 60+ entries, 3+ contradictions, 3+ duplicates; before and after; under 40; duplicates merged; contradictions resolved; one decision explained including a model error | Phase 5 |

**Part 4: Redux (4)**

| PDF requirement | Covered in |
|---|---|
| Slices for auth and session, jobs and companies, applications, events and registrations, saved items, assistant conversation | Phase 6 (the `jobs` slice also holds companies) |
| Actions, reducers, selectors used correctly | Phase 6 |
| DevTools screenshots for at least two slices including conversation | Phase 6; A.2 |
| Leave the assistant and return without losing the thread | Phase 6; A.1 #2 |

**Part 5: JMeter (5)**

| PDF requirement | Covered in |
|---|---|
| Login, job search, application submission through Kafka, event search or registration at 100–500 users: average response time, throughput, error rate | Phase 7b |
| Assistant at 5/10/20/50 users: p50, p95, p99, error rate | Phase 7b |
| Graph of average response time vs concurrency; queueing, inference, DB work, worker capacity, first bottleneck | Phase 7b; A.1 #12 |
| Submit `.jmx`, screenshots, results, graph; explain bottlenecks at each level; compare CRUD and assistant; enough seeded data | Phase 7b; A.1 #8, #12 |

**Part 6: Context, guardrails, observability (3)**

| PDF requirement | Covered in |
|---|---|
| Token tracking per model call, UI display of tokens and context %, warn above 70% | Phase 7a |
| Compaction above a threshold, command, before and after counts, recall proof | Phase 7a |
| `trace_id` per request through Kafka events and service logs; one success and one failure trace with per-stage timing; 50-request latency analysis | Phase 7a; A.1 #4 |
| Guardrails 1–8 | Phase 7a |
| Harness with mock model using production guardrail, validation, authorization and tool modules | Phase 7a |
| Ten required harness cases | Phase 7a |
| Per-case record: input, messages, tools and args, results, answer, guardrail outcome, errors or retries, counts, elapsed time | Phase 7a |
| `agent_harness.json(l)` plus human summary in `METRICS.md` or the report | Phase 7a |
| Pass and fail counts, reliability before and after repair, blocked injection, declined confirmation, repaired call, bounded stop | Phase 7a; A.2 |
| Harness runs from the README with one command; real Ollama transcripts kept | Phase 7a (`make harness`); A.1 #5 |

**Lab 2 submission**

| PDF requirement | Covered in |
|---|---|
| Repo with Dockerfiles, Compose, manifests, ECR and EKS config, Kafka code, Mongo migration, Redux, JMeter plans and results, guardrails, harness source and output | §3 repo layout; Phases 1–7 |
| Screenshots: AWS services, ECR, EKS, endpoint, Kafka flows, Redux DevTools, safety tests | A.2 |
| `requirements.txt` and README updated with local run, harness run and AWS access | Phase 8; A.1 #7 |
| `LabPair-05_Lab2_Report.pdf` with all listed sections | Phase 8 |
| `METRICS.md`, `RUN_LOG.txt`, `AI_USE.md`, pair verification recording | Phase 8 |
| Report checklist: README, screenshots and API tests, METRICS and RUN_LOG, AI_USE and recording, pair parameters and seed counts, git history | Phase 8; A.1 #7–#10 |

**Not required by the PDF, so deliberately not planned:** an Ingress controller (a LoadBalancer Service is allowed), GPU nodes, and a separate database per service.
