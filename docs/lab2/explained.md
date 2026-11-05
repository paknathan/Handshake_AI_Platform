# Lab 2, explained (for the viva)

Both partners have to explain this code and change it live. This guide says **what exists, how a request
travels through it, why each choice was made, and where to edit** for the changes a grader is likely to ask for.
Read it with the code open. Everything named here is a real file or function.

## 1. The 60-second story

Lab 1 was one program (one FastAPI app, MySQL, state kept in memory or on disk). Lab 2 turns it into a
**distributed system**: several small programs that run in separate containers and share one database.

What exists so far (Phases 0 to 2):

1. **MongoDB instead of MySQL.** Same API, same integer ids, different storage.
2. **Sessions in the database** instead of a signed cookie, so any copy of any service can recognise a login.
3. **Files in MongoDB (GridFS)** instead of a local folder, so every container sees the same resumes and pictures.
4. **Six services** (student, company, job, application, event, assistant), each its own Docker image.
5. **One gateway** (nginx) in front: the browser talks only to it, and it forwards each path to the right service.
6. **Docker Compose** runs it all with one command (`make up`), and a **smoke test** proves each service works.
7. **CI** (GitHub Actions) checks every change: lint, tests, image builds, and the Compose smoke test.

Still to come: Kafka, Kubernetes, AWS, Redux, memory layers, JMeter, guardrail harness (see `docs/lab2/weekly-plan.md`).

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
| `scripts/smoke.py` | 33 checks, one real request per service | "how do you know it works?" |
| `backend/tests/` | 297 tests; `test_services_split.py` proves the split is exact | "how do you test it?" |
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
   not already applied → file is a PDF → **store the file** (`storage.save_resume`, which checks size ≤ 10 MB and that the
   bytes really start with `%PDF-`) → **insert the application**. The cheap checks come first so a refused application
   never leaves a file behind.
7. **The database has the last word.** A unique index on `(student_id, job_id)` (`db.ensure_indexes`) stops two
   simultaneous clicks; the loser gets "already applied" and its file is deleted.
8. **Response.** The application is returned as JSON through the same path back.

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
| The assistant still reads data straight from MongoDB | Simplest correct start | **Not yet** calling the other services over HTTP, as the plan intended (planned for later) |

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
| `make up` then `make ps` | "Seven containers, all healthy: MongoDB, six services, and the gateway." |
| `make smoke` | "One real request per service through the gateway: 33 checks." |
| `curl localhost:9056/health` (and 9054 to 9059) | "Each service answers on its own, and says which service it is." |
| `docker compose stop p05-job-svc`, then open the Jobs page, then `docker compose start p05-job-svc` | "Only job search breaks (the gateway answers 504 for those paths); everything else still works, and job search is back about a second after the service starts. That is the point of splitting." |
| `docker exec -it p05_mongo mongosh -u handshake -p changeme --authenticationDatabase admin p05_handshake` then `db.sessions.find()` | "Sessions live in the database, stored as hashes." |
| `make test` | "297 backend tests, run against a real MongoDB; the split test proves no endpoint is in two services." |

## 9. Honest limits (say these before they are asked)

- The assistant reads job and event data from MongoDB directly. Calling the other services over HTTP is planned.
- Services share one database, so they are not independent in the strictest sense.
- One MongoDB instance (no replica set), and no transactions across collections.
- There is no "delete student" feature, so Lab 1's cascade-delete test became a unique-index test.
- The migration skipped 25 duplicate applications that Lab 1's seed had created, because the new unique index allows only
  one application per student and job.
- The CI workflow has been written and checked locally, but has not yet run on GitHub (nothing is pushed).

## 10. Likely viva questions

- **Why did you split it this way?** Each service owns a part of the product (people, jobs, applications, events,
  assistant) and can be built, scaled, and restarted on its own. They share the code and the database to keep the
  project manageable.
- **What happens if the job service goes down?** Job search fails; applying, events, login and the assistant keep
  working, because the gateway routes by path and the others are separate processes.
- **How does the gateway know where to send a request?** The `map` in `nginx.conf.template`, first match wins.
- **How do two copies of a service agree who is logged in?** They all look the session up in MongoDB.
- **How is a double click on "Apply" handled?** The code checks first, and a unique index decides if two arrive together.
- **How do you stop a student reading someone else's resume?** Resumes are never served publicly; only the company
  that owns the job can fetch one, through an authenticated route that checks ownership (`get_owned_application`).
- **How would you scale it?** Run more copies of a service; they share state only through MongoDB, so that works
  (the Kubernetes phase does exactly that).
- **How do you know it works?** 297 tests, a 33-check smoke test through the real gateway, and CI on every change.
