# Lab 2, explained (for the viva)

Both partners have to explain this code and change it live. This guide says **what exists, how a request
travels through it, why each choice was made, and where to edit** for the changes a grader is likely to ask for.
Read it with the code open. Everything named here is a real file or function.

## 1. The 60-second story

Lab 1 was one program (one FastAPI app, MySQL, state kept in memory or on disk). Lab 2 turns it into a
**distributed system**: several small programs that run in separate containers and share one database.

What exists so far (Phases 0 to 3):

1. **MongoDB instead of MySQL.** Same API, same integer ids, different storage.
2. **Sessions in the database** instead of a signed cookie, so any copy of any service can recognise a login.
3. **Files in MongoDB (GridFS)** instead of a local folder, so every container sees the same resumes and pictures.
4. **Six services** (student, company, job, application, event, assistant), each its own Docker image.
5. **One gateway** (nginx) in front: the browser talks only to it, and it forwards each path to the right service.
6. **Docker Compose** runs it all with one command (`make up`), and a **smoke test** proves each service works.
7. **CI** (GitHub Actions) checks every change: lint, tests, image builds, the Compose smoke test and the Kafka failure cases.
8. **The assistant calls the other services over HTTP** (`assistant/platform.py`), as the logged-in student, instead of reading the database itself.
9. **Kubernetes files and AWS scripts** (`k8s/`, `infra/`, the deploy workflow): the whole system described once, ready to run on EKS.
10. **Kafka and four workers.** Applying, registering, changing a status and posting a job are queued as events; a worker does
   the database write a moment later. Full details: `docs/lab2/kafka.md`.

Still to come: running it on AWS (your account),  Redux, memory layers, JMeter, guardrail harness (see `docs/lab2/weekly-plan.md`).

## 2. The picture

```
                       ┌─────────────────────────────────────────────┐
 Browser ──► nginx ────┤ /api/jobs ................ job-svc          │
 (9050/9051)  gateway  │ /api/jobs/1/apply ........ application-svc  │──► MongoDB (9052)
              + website│ /api/events .............. event-svc        │      collections + GridFS
                       │ /api/auth, /api/students . student-svc      │
                       │ /api/companies/me ........ company-svc      │
                       │ /api/assistant ........... assistant-svc ───┼──► Ollama (language model, on your Mac)
                       └─────────────────────────────────────────────┘
```

The code is layered and a test enforces it: `core` ← `models` ← `schemas`/`services` ← `routers` ← `apps` (each may only
import what is beneath it), and the platform never imports the `assistant`, `tools` or `evals` packages
(`backend/tests/test_architecture.py`; see `docs/ARCHITECTURE.md`).

Key idea: **all six services run the same code base** (`backend/`). Each one just switches on a different set of
routes. That is why the split was mostly regrouping files, not rewriting logic.

## 3. Where things are

| Path | What it does | Read it when asked about |
|---|---|---|
| `backend/apps/factory.py` | Builds a FastAPI app from a list of routers (CORS, error handler, `/health`) | "how does each service start?" |
| `backend/apps/student.py` … `assistant.py` | One tiny file per service: which routers it owns | "which service owns X?" |
| `backend/main.py` | The all-in-one app (every router in one process), used by tests and quick local runs | "why is there also a main.py?" |
| `backend/routers/` | HTTP only: read the request, call a service, shape the response | "where is the endpoint?" |
| `backend/services/` | The business rules and database queries (no HTTP) | "where is the logic?" |
| `backend/models/` | Document classes (`Student`, `Job`, …) and the base class that converts values for MongoDB | "how is data stored?" |
| `backend/core/` | The kernel everything else builds on: `config.py` (settings; the only file that reads the environment), `db.py` (MongoDB client, integer ids, indexes, query helpers), `exceptions.py` (domain errors) | "how do you talk to MongoDB?" |
| `backend/assistant/` | The AI part: agent loop and safety layers, the tools the model may call, the Ollama client, the confirmation gate | "how does the assistant work?" |
| `backend/tools/` and `backend/evals/` | Scripts run by hand: seeding, migration, indexes; and the Part B/C evidence scripts. Nothing in the running platform imports them | "how did you load the data?" |
| `backend/services/session_service.py` | Create, look up, and delete server-side sessions | "how does login work?" |
| `backend/services/storage.py` | Resumes and pictures in GridFS | "where do uploads go?" |
| `backend/services/assistant_service.py` | Chat state stored in MongoDB, one message at a time per student | "how does the assistant scale?" |
| `backend/docker/Dockerfile.<service>` + `backend/requirements/` | One image per service with only its own packages | "how is a service built?" |
| `frontend/nginx.conf.template` | The gateway's routing table | "how does the gateway route?" |
| `docker-compose.yml` | The whole stack: containers, network, ports, start order | "how do you run it?" |
| `backend/assistant/platform.py` | How the assistant reaches jobs, events and preferences: `HttpPlatform` (calls the other services as the student) or `DirectPlatform` (in-process, for tests) | "how does the assistant use the other services?" |
| `k8s/` and `infra/` | The Kubernetes description of the whole system (base + local/aws overlays), and the scripts that create the EKS cluster, push to ECR, deploy, seed and collect evidence | "how do you run it on AWS?" |
| `backend/messaging/` | The Kafka plumbing: topics, the event envelope (`event_id` is the idempotency key), publishing, and the consumer loop (handle, retry, dead-letter, commit last). Knows nothing about jobs | "how do you use Kafka?" |
| `backend/workers/` | `registry.py`: which worker reads which topic and what it calls; `main.py`: runs one worker | "what are the workers?" |
| `scripts/smoke.py` | 37 checks, one real request per service (waits for the workers) | "how do you know it works?" |
| `scripts/kafka_failures.py` | The three failure cases against the real stack, with real kills | "what if a worker crashes?" |
| `backend/tests/` | 335 tests; `test_services_split.py` proves the split is exact | "how do you test it?" |
| `.github/workflows/ci.yml` | What runs on every change | "what is your CI?" |

## 4. Follow one request: "a student applies to a job"

`POST /api/jobs/7/apply` with a PDF.

1. **Browser → nginx.** The React app always calls `/api/...` on its own address (`frontend/src/api/client.js`).
2. **nginx picks the service.** `frontend/nginx.conf.template` has a `map` from the path to a service.
   `/api/jobs/7/apply` matches `^/api/jobs/[0-9]+/apply$`, so it goes to `p05-application-svc:9057`. The rule sits
   *above* the general `/api/jobs` rule (which goes to job-svc); the first match wins. nginx forwards the path unchanged.
3. **The service accepts the `/api` prefix.** `apps/factory.py` sets `root_path="/api"`, so `/api/jobs/7/apply`
   and `/jobs/7/apply` reach the same route.
4. **Who is this?** The route depends on `get_current_student` (`backend/routers/dependencies.py`). It reads the
   `p05_session` cookie, asks `session_service.lookup` for the session in MongoDB (rejecting an expired one), checks the
   role is `student`, and loads the student. Failure gives `401`.
5. **The route** (`routers/application_routes.py`, `apply_to_job`) only passes the upload to the service.
6. **The rules** (`services/application_service.py`, `apply_to_job`), in this order: job exists → deadline not passed →
   not already applied → file is a PDF → **store the file** (`storage.save_resume`) → give the application its id →
   **publish `application.created` to Kafka**. The cheap checks come first so a refused application never leaves a file
   behind. The publish waits for Kafka's acknowledgement; if Kafka is down the file is deleted again and the client gets `503`.
7. **The API replies `202 Accepted`** with the application as `Pending`. Nothing has been written to the database yet.
8. **The application-worker** (`workers/registry.py` → `application_service.store_application`) reads the message from
   Kafka, writes the application (the id comes from the event; a unique index allows one per student and job), records the
   event in `processed_events`, and only **then** commits its Kafka offset. This takes a few milliseconds.
9. **Why the offset is committed last:** if the worker dies after the write but before the commit, Kafka sends the message
   again, and the repeat changes nothing (idempotent). Neither lost nor duplicated: `make failures` shows it.

## 5. Follow a login

`POST /api/auth/student/login` → student-svc → `auth_service.authenticate_student` finds the student by email
(case-insensitive) and checks the password with bcrypt. Then `session_service.create` makes a random token
(`secrets.token_urlsafe(32)`), stores a session document `{role, user_id, expires_at}` in MongoDB under the **SHA-256 of the
token**, and the route puts the token in an **HttpOnly** cookie. Why hash it? If someone copied the sessions
collection they still could not log in. Why a server-side session? Every service can look it up, you can log someone
out for real (`/auth/logout` deletes it), and expiry is enforced by the server (default 8 hours,
`SESSION_TTL_SECONDS`), with a TTL index cleaning old sessions up.

## 6. Decisions and why (the "why did you…?" answers)

| Decision | Why | Trade-off to admit |
|---|---|---|
| One shared database, each service writes only its own collections | Fast to build, no cross-service transactions; the lab asks for services, not for separate databases | Services are coupled through the data. A stricter design gives each service its own database and talks over APIs |
| Same code base, six entry points | One place for the rules; the lab's "Dockerfile per service" is still true (own image, own packages, own command) | Each image contains code it does not use |
| Keep integer ids (a `counters` collection) | The API, the URLs and the frontend stay exactly as in Lab 1 | Counters are an extra thing to keep consistent (this is why a reset drops everything together) |
| Unique indexes for "one per student and job" etc. | The database enforces it even under concurrent requests; checking in code alone can race | Needs the indexes created (done at every start, `ensure_indexes`) |
| GridFS for files | Every container sees the same files, no shared disk | Slower than a file server for very large files; fine at ≤ 10 MB |
| Gateway re-resolves service names (`resolver` in nginx) | A recreated container gets a new IP; before this fix the gateway returned 502 | A few seconds of cache (`valid=5s`) |
| `root_path="/api"` instead of rewriting URLs in nginx | One simple rule: nginx forwards unchanged | The Swagger docs are on each service's own port (e.g. `localhost:9056/docs`), not through the gateway |
| Assistant state in MongoDB with a 180 s **lease** | A second copy of the service can continue a chat; the lease replaces an in-process lock, which cannot work across copies | A second message sent while the first is answering is refused, not queued |
| Apply and register are queued (write-behind): the API only validates and publishes, a worker writes | The API cannot lose a request by dying between two writes, a busy or dead worker does not block users, and the lab's idempotency and crash cases become real | The answer is `202`, not `201`, and the data appears a moment later (eventual consistency) |
| Status change and new job are announcements: the API saves, then publishes | The company's own action must not fail because a notification could not be sent | If Kafka is down at that instant the event is lost (logged); a transactional outbox would fix it |
| The offset is committed after the write, and handlers are idempotent | A crash makes the message come back ("at least once") instead of vanishing, and the repeat is harmless | Needs unique indexes and care in every handler |
| No broker configured means the handlers run in-process | The tests and `uvicorn main:app` work without Kafka, with the same code and rules | A slightly different timing from the real thing |
| The assistant calls job-svc, event-svc and student-svc over HTTP, forwarding the student's own login | The services check authorization themselves, so the assistant can never read or change what the student could not; it shows the services working as a system | Slower than a function call, and a service being down breaks that tool (it answers with a clear message) |

## 7. "If the grader asks you to change…"

| Change | Where to edit |
|---|---|
| Add a field to a job (e.g. `remote`) | `models/job.py` (`fields`), `schemas/job.py` (the request and response shapes), where it is set: `services/company_service.py` `create_job` |
| Add a new endpoint | the logic in the owning service file (`services/…`), the route in the router that service owns (`routers/…`), a rule in `frontend/nginx.conf.template` **only if the path prefix is new**, and the path in `tests/test_api_contract.py` `EXPECTED`. `test_services_split.py` then checks it lives in exactly one service |
| Change the session length | `SESSION_TTL_SECONDS` in the environment (default in `core/config.py`) |
| Change the resume size limit | `max_resume_bytes` in `core/config.py`, and `client_max_body_size` in the nginx template |
| Change a port | the `EXPOSE`, health check and `CMD` in that service's Dockerfile, its `ports:` in `docker-compose.yml`, and its entry in `nginx.conf.template` |
| Add a seventh service | a file in `apps/`, a `Dockerfile.<name>` and `requirements/<name>.txt`, a block in `docker-compose.yml`, a rule in nginx, a line in `tests/test_services_split.py` |
| Make a collection field unique | `core/db.py` `ensure_indexes` |
| Change the assistant's rules or tools | `assistant/agent.py` (loop and safety) and `assistant/tools.py` (the tools) |

## 8. Things to demo, and what to say

| Do | Say |
|---|---|
| `make up` then `make ps` | "Thirteen long-running containers, all healthy: MongoDB, Kafka, six services, four workers and the gateway (plus a job that creates the topics and exits)." |
| `make smoke` | "One real request per service through the gateway: 37 checks, including waiting for the workers." |
| `make failures` | "The three failure cases against real Kafka: a duplicate event, a worker killed mid-processing, and a poison message." |
| `docker compose stop p05-application-worker`, apply for a job (you get a success message), open *My applications* (empty), `docker compose start p05-application-worker`, refresh | "The request was accepted and is waiting in Kafka. Nothing is lost while the worker is down; when it returns, the application appears." |
| `docker logs -f p05-application-worker` while applying | "Each event: handled, offset committed. Retries and dead-lettering show up here too." |
| `make dlq` | "The dead-letter topic: messages that failed for good, with the reason in the headers." |
| `curl localhost:9056/health` (and 9054 to 9059) | "Each service answers on its own, and says which service it is." |
| `docker compose stop p05-job-svc`, then open the Jobs page, then `docker compose start p05-job-svc` | "Only job search breaks (the gateway answers 504 for those paths); everything else still works, and job search is back about a second after the service starts. That is the point of splitting." |
| `docker exec -it p05_mongo mongosh -u handshake -p changeme --authenticationDatabase admin p05_handshake` then `db.sessions.find()` | "Sessions live in the database, stored as hashes." |
| `make test` | "335 backend tests, run against a real MongoDB; the split test proves no endpoint is in two services." |

## 9. Honest limits (say these before they are asked)

- The assistant reaches the platform over HTTP when deployed, but the tests and the all-in-one app use an in-process version of the same layer (tests check the two give the same answers).
- Services share one database, so they are not independent in the strictest sense.
- One MongoDB instance (no replica set), and no transactions across collections.
- There is no "delete student" feature, so Lab 1's cascade-delete test became a unique-index test.
- The migration skipped 25 duplicate applications that Lab 1's seed had created, because the new unique index allows only
  one application per student and job.
- Kafka: announcements (status change, new job) are saved first and published after, so a Kafka outage at that instant loses the
  event; there is one broker and no replication; there is no tool to replay the dead-letter topic yet. See `docs/lab2/kafka.md`.
- The CI workflow has been written and checked locally, but has not yet run on GitHub (nothing is pushed).

## 10. Likely viva questions

- **Why did you split it this way?** Each service owns a part of the product (people, jobs, applications, events,
  assistant) and can be built, scaled, and restarted on its own. They share the code and the database to keep the
  project manageable.
- **What happens if the job service goes down?** Job search fails; applying, events, login and the assistant keep
  working, because the gateway routes by path and the others are separate processes.
- **How does the gateway know where to send a request?** The `map` in `nginx.conf.template`, first match wins.
- **How do two copies of a service agree who is logged in?** They all look the session up in MongoDB.
- **How is a double click on "Apply" handled?** The API checks first; if two requests slip through before the first is written,
  both are queued, and the worker's unique index keeps one application and deletes the other's file.
- **What if Kafka is down?** Applying and registering fail cleanly with `503` (the stored file is removed, nothing is half-done).
  Status changes and new jobs still succeed; only the notification or index entry is missed (logged).
- **What if a worker crashes mid-message?** It had not committed its offset, so Kafka redelivers the message to the next worker;
  the idempotent handler makes the repeat harmless. We tested it by killing the container (`make failures`).
- **What is a dead-letter topic?** Where a message goes after 3 failed attempts (or if it is not valid JSON), with the reason, so
  one bad message cannot block the ones behind it.
- **Why 202 and not 201?** The request is accepted and queued; the record is created by the worker a moment later.
- **How do you stop a student reading someone else's resume?** Resumes are never served publicly; only the company
  that owns the job can fetch one, through an authenticated route that checks ownership (`get_owned_application`).
- **How would you scale it?** Run more copies of a service; they share state only through MongoDB, so that works
  (the Kubernetes phase does exactly that).
- **How do you know it works?** 335 tests, a 37-check smoke test through the real gateway, the Kafka failure cases against the real broker, and CI on every change.
