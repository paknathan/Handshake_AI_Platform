# Architecture

How the code is organised and why. The dependency rules below are **enforced by tests**
(`backend/tests/test_architecture.py`, `backend/tests/test_services_split.py` and
`frontend/tests/architecture.test.mjs`), so they can't quietly erode.

## The backend in one picture

```
backend/
  core/        the kernel: settings, MongoDB access, domain errors        imports nothing of ours
  messaging/   Kafka plumbing: topics, events, publish, consumer loop      imports core
  models/      document types (Student, Job, ...)                          imports core
  schemas/     request and response shapes (Pydantic)                      imports models
  services/    business rules and database queries, no HTTP               imports core, messaging, models, schemas
  assistant/   the AI assistant: agent loop, tools, model client          imports core, messaging, models, schemas, services
  workers/     Kafka handlers (one registry table + the process entry)    imports core, messaging, models, services
  routers/     HTTP only: parse the request, call a service, shape reply   imports core, models, schemas, services
  apps/        one runnable FastAPI app per service (+ the app factory)    imports core, routers, services
  main.py      the all-in-one app (every router), for tests and local dev  imports apps, routers, messaging, workers
  tools/       seed, migrate, create indexes (run by hand)                  imports core, models, services
  evals/       Part B/C evidence scripts (run by hand)                      imports core, models, schemas, services, assistant
  docker/      one Dockerfile per service
  requirements/ common.txt + one list per service, and all.txt / dev.txt / migrate.txt
  tests/       pytest suite
```

The arrows only point **down**: a package may import the ones beneath it, never above. Nothing in the running
platform imports `tools/` or `evals/`, and the only platform file that imports `assistant/` is
`services/assistant_service.py`, so the platform can be read, tested and run without knowing how the AI works.
Likewise only `main.py` (the in-process, no-Kafka mode) imports `workers/`: the API services publish events and never
import the code that handles them.
`test_architecture.py` fails the build if any of this is broken.

```
 main ──► apps ──► routers ──► services ──► models ──► core
                       │            │          ▲          ▲
                       │            ├─► schemas ┘          │
                       │            └─► assistant ─────────┘   (only services/assistant_service.py)
 tools, evals ──► any of the above, never the other way round
```

| Package | Responsibility | Must not |
|---|---|---|
| `messaging/` | `topics.py`, `events.py` (the envelope), `bus.py` (publish to Kafka, or run handlers in-process when there is no broker), `idempotency.py`, `consumer.py` (read, handle, retry, dead-letter, commit last) | Import any package of ours except `core`; know anything about jobs or applications |
| `workers/` | `registry.py` says which handler reads which topic; `main.py` runs one worker. Handlers only unpack the event and call a `services/` function | Contain business rules |
| `core/` | `config.py` (the **only** module that reads environment variables), `db.py` (MongoDB client, integer ids, indexes, query helpers), `exceptions.py` (`BadRequestError` 400, `AuthenticationError` 401, `NotFoundError` 404, `PayloadTooLargeError` 413) | Import any other package of ours |
| `models/` | Document classes: the fields of each collection, and how values convert for MongoDB | Import services, routers, schemas, assistant |
| `schemas/` | Pydantic request/response models and their validation. `from_job(...)`-style constructors turn documents into responses | Import services or routers |
| `services/` | Business rules and database queries (PyMongo), file storage (GridFS), sessions, password hashing. Raise `DomainError`s | Import FastAPI/Starlette, routers or apps |
| `assistant/` | `agent.py` (the loop, safety layers), `tools.py` (what the model may call), `confirmation.py`, `model_client.py` (the only code that talks to Ollama) | Import routers or apps |
| `routers/` | Parse the request, call **one** service function, shape the response. `dependencies.py` holds `get_current_student` / `get_current_company`. Set or clear the login cookie | Query the database, open files, raise `HTTPException`, hold business rules |
| `apps/` | `factory.py` builds a FastAPI app from a list of routers; one tiny file per service says which routers it owns | Contain logic |

## Services

The same code runs as six services, each in its own container (see `apps/__init__.py` and the README):
student (9054), company (9055), job (9056), application (9057), event (9058), assistant (9059), behind one nginx
gateway. `test_services_split.py` proves that together they expose exactly the documented API and that no
endpoint lives in two of them.

## Conventions
- **Errors:** a service raises a `DomainError`; `apps/factory.py` turns it into `{"detail": message}` with the
  right status code (the same shape FastAPI uses for its own 422s). Something that belongs to another company is
  a **404, not a 403**, so ids can't be probed.
- **Validation:** shape and size rules live in the Pydantic schemas (bad input is a clean 422 and never reaches
  the database). Rules that need the database or other state live in services.
- **Consistency:** unique indexes (`core/db.py::ensure_indexes`) enforce "one application per student and job",
  "one registration per student and event", unique emails and so on, even when two requests arrive together.
- **Uploads:** only `services/storage.py` touches file storage (MongoDB GridFS). Pictures are public; resumes are
  private and only streamed after an ownership check. A stored resume path can never point outside its bucket.
- **Sessions:** server-side, in MongoDB (`services/session_service.py`); the cookie holds only a random token.
- **Search text** is matched as a literal, case-insensitive substring (`core/db.py::contains` escapes it).

## Following one request: "apply to a job"
1. `POST /api/jobs/12/apply` → nginx sends it to **application-svc** (`frontend/nginx.conf.template`).
2. `routers/application_routes.py::apply_to_job` (which also runs `get_current_student`).
3. It calls `application_service.apply_to_job(db, student, 12, content_type, file)`.
4. The service loads the job (`job_service.get_job` → `NotFoundError`), checks the deadline and duplicates
   (`BadRequestError`), stores the PDF through `storage.save_resume`, and publishes `application.created` to Kafka
   (`messaging`). If Kafka cannot take it, the file is removed and a `ServiceUnavailableError` (503) is raised.
5. The router answers `202 Accepted` with `ApplicationOut.from_application(...)`. Any `DomainError` becomes JSON in `apps/factory.py`.
6. The application worker (`workers/registry.py`) reads the event and calls `application_service.store_application`, which
   writes the application idempotently; then it commits its Kafka offset. See `docs/lab2/kafka.md`.

A longer, annotated version of this is in `docs/lab2/explained.md`.

## Adding a feature (checklist)
1. New or changed data? Edit/add a class in `models/` (and export it in `models/__init__.py`); add any index to
   `core/db.py::ensure_indexes`.
2. Add request/response models in the right `schemas/` module and export them in `schemas/__init__.py`.
3. Put the logic in a `services/` function (take the MongoDB `db` and plain values; raise `DomainError`).
4. Add a thin route in the router file of the service that owns it. If the path prefix is new, add a rule to
   `frontend/nginx.conf.template`.
5. Write tests, add the endpoint to `tests/test_api_contract.py`, and update the guide in `docs/`.

## Tests
- Backend: `make test-backend` (needs MongoDB: `make mongo-up`). It runs against a separate `p05_handshake_test`
  database that is rebuilt on every run.
- Frontend: `make test-frontend` (architecture checks).
- Whole stack: `make up && make smoke`.

## The assistant (Part B and C)
```
routers/assistant_routes.py     POST /assistant/chat, /assistant/confirm   (HTTP only)
services/assistant_service.py   per-student conversation stored in MongoDB + web confirmation hand-off
assistant/agent.py              run_assistant(): the hand-built loop, iteration ceiling, repair path,
                                injection wrapper, confirmation gate (no agent framework)
assistant/tools.py              the five tool schemas + implementations (always return a string)
assistant/confirmation.py       confirm_action(tool_name, arguments, auto_approve=False)
assistant/platform.py           how the assistant reaches jobs, events and preferences: over HTTP (deployed) or in-process (tests)
assistant/model_client.py       ModelClient.complete(messages, tools) + OllamaModelClient:
                                the ONLY code that talks to Ollama
```
Tools do not query anything themselves: they ask the platform layer (`assistant/platform.py`), which calls the job, event and student
services **over HTTP as the logged-in student** when the assistant runs as its own service (`HttpPlatform`), and calls the same
service functions in-process in the tests and the all-in-one app (`DirectPlatform`). Both return the same data. Tools catch every
exception and return a string. `save_job_or_event` uses `saved_service.save_job` for jobs and the existing
`event_service.register_for_event` for events, so eligibility and duplicate rules are the same as in the UI.
Which tool does what, and what each returns, is in `assistant/tools.py`.

How a gated call flows on the web: the loop asks `confirm_action`; the web approver raises
`ConfirmationRequired`; the loop pauses and `/assistant/chat` returns a `pending_action` (stored in MongoDB);
the student answers via `/assistant/confirm`; `resume_assistant` runs or cancels the call and the model answers.
