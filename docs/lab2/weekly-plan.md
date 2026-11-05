# Lab 2 Weekly Plan (Pair 05)

Due **Mon 16 Nov 2026**. Today is Wed 4 Nov. This turns the phases in [plan.md](plan.md) into tasks with dates, owners and exit gates.

> Folder names in this plan predate the final layout: `shared/` became `backend/core/`, and `services/<name>` became `backend/apps/` (see `docs/ARCHITECTURE.md`).

Roles: **A = Platform** (CI/CD, Docker, Kubernetes, AWS, Kafka), **B = Data, Agent, UI** (Mongo, memory, tracing, guardrails, harness, Redux). Decide together who is A and who is B.

**Rhythm:** a 15-minute sync every day (what finished, what is blocked, what is next). Every task is a branch and a PR; the other partner reviews. Tick the boxes as you go.

| Week | Dates | Theme | Gate at the end |
|---|---|---|---|
| 1 | Wed 4 Nov – Sun 8 Nov | Foundations: CI, AWS, Mongo migration, infra in the cluster | **Gate 1** (Sun 8 Nov) |
| 2 | Mon 9 Nov – Sun 15 Nov | Build, deploy, prove, document | **M1** Tue 10 Nov, **M2** Thu 12 Nov, **freeze** Fri 13 Nov, **Gate 2** Sun 15 Nov |
| Final day | Mon 16 Nov | Submit | Submitted |

---

## Week 1: Wed 4 Nov – Sun 8 Nov (Foundations)

**Goal:** CI is green, AWS and EKS are ready, the whole app runs on MongoDB, and Mongo, Kafka and Ollama already run in the cluster. App code is not split into services yet.

### Both partners (Wed 4 – Thu 5 Nov)
- [ ] Email the instructor: is our own AWS account OK, is an EKS cluster assigned, which Ollama model or GPU option is allowed, and how pairs should share access
- [ ] Decide A and B; add the partner as a GitHub collaborator; confirm the repo is **private**
- [ ] Pick one canonical copy of the repo and archive the other folder
- [ ] Push the `lab2` branch **when you are ready** (nothing has been pushed yet)
- [ ] Turn on branch protection for `main` (PR required, CI green, one review)

### Partner A: Platform
| Day | Task | Done when |
|---|---|---|
| Wed 4 | AWS account setup: root MFA, billing alarm, IAM users for both, `aws configure`, pick region | `aws sts get-caller-identity` works for both |
| Wed 4 | Install `eksctl`, `kustomize`, `kubeconform`, `hadolint`, `jmeter` (and Java) | Each prints a version |
| Thu 5 | `Makefile` with `test`, `lint`, `up`, `down`, `smoke`, `harness` targets | `make test` runs the current suite |
| Thu 5 | `.github/workflows/ci.yml` v1: lint, backend tests (Python 3.12 and `mongo:7`), frontend test and build, hygiene and gitleaks | CI green on a PR |
| Thu 5 | Check vCPU quota; create the EKS cluster `p05-handshake` with a `p05-ng` node group (≥ 16 GB RAM nodes) | `kubectl get nodes` shows Ready nodes |
| Fri 6 | Add Mongo and Kafka to `docker-compose.yml` (ports 9052, 9053), passwords from `.env` | `docker compose up` starts both, healthy |
| Fri 6 | Create the ECR repositories `p05-*` and test one push | Images visible in ECR |
| Sat 7 | Kubernetes manifests for **Mongo, Kafka, Ollama** (StatefulSets and PVCs, EBS CSI add-on) and deploy them to EKS | Pods Running; Kafka topic can be created; Ollama pulls and answers a prompt |
| Sun 8 | Skeleton for the split: `services/`, `shared/`, `workers/` folders, Dockerfile template, nginx gateway routing table, `k8s/base` and kustomize overlays | Folders and templates committed; no behaviour change |

### Partner B: Data, Agent, UI
| Day | Task | Done when |
|---|---|---|
| Wed 4 | Mongo schema: collections, indexes (unique `student_id`+`job_id`, TTL on `sessions`), `shared/db.py` | Design written in the plan, reviewed by A |
| Thu 5 | Repository modules for students, companies, jobs, applications, events, registrations | Unit tests pass against Mongo |
| Fri 6 | Sessions in Mongo with expiry; bcrypt kept; GridFS for resumes and pictures | Login, logout and expired-session tests pass |
| Sat 7 | Port `conftest.py` and the 15 test files to Mongo | Existing suite passes with the same behaviour |
| Sat 7 | Seed generator on Mongo (SEED=5, Lab 1 counts) and `--scale load` profile; `migrate_mysql_to_mongo.py` | Counts match Lab 1; load profile has 1,000+ students and a credentials CSV |
| Sun 8 | UI clicked through against Mongo; assistant tools still work; merge to `main` | CI green; demo of login, search, apply, register |

### Gate 1: Sun 8 Nov (evening check, 20 minutes)
- [ ] CI green on `main`; both partners have merged at least one PR
- [ ] Both partners can run `kubectl get nodes` on `p05-handshake`
- [ ] Mongo, Kafka and Ollama run on EKS
- [ ] The entire app runs on MongoDB with the full test suite passing
- [ ] Compose starts Mongo and Kafka locally
- [ ] Skeleton for the split is ready

**If Gate 1 slips:** finish the Mongo migration first (everything depends on it), and drop the EKS infra deployment from Sunday into Monday morning.

---

## Week 2: Mon 9 Nov – Sun 15 Nov (Build, deploy, prove)

**Goal:** all services, Kafka, memory, Redux, tracing and guardrails work locally and on AWS, then you collect evidence and write the report.

### Mon 9 Nov
- **A:** Split the monolith into six services over `shared/`; shared auth dependency; per-service `requirements.txt`
- **B:** Assistant state (conversations, pending confirmations) moved to Mongo; assistant tools switched to HTTP calls with timeouts; Redux Toolkit store and `auth` slice replacing the Context providers

### Tue 10 Nov: **M1**
- **A:** Dockerfiles for all six services and the frontend; full Compose stack; `scripts/smoke.py`; `docs/lab2/api-tests.md`
- **B:** Remaining Redux slices (jobs, applications, events, saved, assistant); `GET /assistant/conversation`; seed `assistant_rules`
- **M1 check:** `make up && make smoke` passes from a clean clone; screenshots of `docker compose ps` and health checks

### Wed 11 Nov
- **A:** `shared/kafka_lib` (producer, consumer with manual commit, retries, DLQ) **by midday**; producers and workers for application, event and job flows
- **B:** `student_memory`, `/memory` command, prompt injection of memory as untrusted data; `seed_memory.py` (60+ entries); consolidation worker skeleton once `kafka_lib` lands; start token tracking (`prompt_eval_count`, `eval_count`)
- Also **A:** first push of all images to ECR through `deploy.yml`

### Thu 12 Nov: **M2**
- **A:** Kubernetes manifests for the six services and workers; deploy to EKS; run the three Kafka failure demos locally (then on EKS); log them in `RUN_LOG.txt`
- **B:** Consolidation verified (60+ to under 40, contradictions resolved); compaction and `/compact`; `trace_id` through logs and Kafka headers; guardrails 3 and 6 filled in
- **M2 check:** all pods Ready on EKS; one end-to-end request through the LoadBalancer; Kafka flow visible; assistant answers on AWS

### Fri 13 Nov: **Feature freeze at 18:00**
- **A:** JMeter plans and runs for login, job search, application submission, and event search or registration (100, 200, 300, 400, 500); full AWS verification
- **B:** `make harness` complete with all ten cases and `agent_harness.jsonl`; assistant JMeter plan (5, 10, 20, 50); `trace_50.py`; real Ollama transcripts for Guardrails 1–8
- After 18:00 only bug fixes, no new features

### Sat 14 Nov: Evidence day
- [ ] Capture every item on the screenshot checklist (A.2 in plan.md)
- [ ] JMeter graphs and the per-level bottleneck table
- [ ] Update `METRICS.md`, `RUN_LOG.txt`
- [ ] README: derived values, seed counts, run locally, run harness, access AWS
- [ ] Root `requirements.txt`
- [ ] `AI_USE.md`: each partner, one wrong output, detection, fix
- [ ] Draft the report and the architecture diagram

### Sun 15 Nov: Wrap-up, **Gate 2**
- [ ] Report PDF finalized as `LabPair-05_Lab2_Report.pdf`
- [ ] Five-minute recording, both partners running the system and speaking
- [ ] Viva rehearsal: each partner explains three random files from the other's work and makes one small live change
- [ ] **Cold restore rehearsal:** tear down and bring back up with `make aws-up`, then time it
- [ ] Final AWS verification, then scale the node group to 0 (or delete the cluster)
- [ ] Git-history screenshot with both partners; `lab2` tag created
- [ ] Repo hygiene check passes (no venv, `node_modules`, `__pycache__`, secrets)

### Gate 2: Sun 15 Nov (evening)
Everything in the Lab 2 submission list exists. If any item is missing, Monday is for that item only.

---

## Final day: Mon 16 Nov
- [ ] Re-read the PDF's submission section against the repo one last time
- [ ] Repo private, graders invited, `lab1` and `lab2` tags present, history shows both partners
- [ ] Report PDF, README, `requirements.txt`, `METRICS.md`, `RUN_LOG.txt`, `AI_USE.md`, recording all present
- [ ] Submit as the course requires
- [ ] Keep the code, manifests and seed scripts intact so the AWS demo can be restored on the scheduled day

---

## If you fall behind: what to cut, in order

Never cut anything that is graded in the rubric, the cold restore rehearsal, or the evidence capture.

1. Autoscaling (HPA): keep replica counts and resource limits only.
2. The AWS JMeter confirmation run: run the full set locally and say so.
3. Per-service OpenAPI exports: keep one set through the gateway.
4. Real microservice split: if not done by end of Tue 10 Nov, switch to six images from one codebase with different entrypoints, and keep the per-service Dockerfiles.
5. LLM-based consolidation for exact duplicates: use deterministic merging and use the LLM only for contradictions.

## Biggest risks by week

| Week | Risk | Early warning |
|---|---|---|
| 1 | EKS quota or permission blocks | `eksctl create cluster` fails on Thu 5 |
| 1 | Mongo migration takes longer than 4 days | Tests not ported by Sat 7 |
| 2 | Ollama too slow on AWS | First assistant reply on EKS takes over a minute |
| 2 | Kafka failure demos are flaky | Duplicate or lost events in the Thu 12 run |
| 2 | Cold restore takes too long | Rehearsal on Sun 15 takes more than the demo slot |
