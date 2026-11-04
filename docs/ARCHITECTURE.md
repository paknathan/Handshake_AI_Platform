# Architecture

How the code is organised and why. The rules below are **enforced by tests**
(`backend/tests/test_architecture.py` and `frontend/tests/architecture.test.mjs`), so
they can't quietly erode.

## Backend (FastAPI + PyMongo + MongoDB)

```
request ─► routers/ ─► services/ ─► models/ + db.py ─► MongoDB
              │            │
          schemas/     exceptions.py (DomainError)  ──► one handler in main.py ─► JSON {"detail": ...}
```

| Layer | Folder | Responsibility | Must not |
|---|---|---|---|
| Routers | `routers/` | Parse the request, call **one** service function, shape the response (`response_model`). Set/clear the login cookie. | Query the database, open files, raise `HTTPException`, hold business rules |
| Services | `services/` | Business rules and database queries (PyMongo), file storage (GridFS), password hashing. Raise `DomainError`s. | Import FastAPI/Starlette; know about HTTP |
| Models | `models/` | Table definitions. | Import services, routers or schemas |
| Schemas | `schemas/` | Pydantic request/response models and their validation rules, split by domain. `from_job(...)`-style constructors turn ORM rows into responses. | Import services or routers |
| Config | `config.py` | The only module that reads environment variables. Everything else uses `settings`. | |
| Dependencies | `dependencies.py` | `get_current_student` / `get_current_company` (who is logged in). | |
| Errors | `exceptions.py` | `BadRequestError` 400 · `AuthenticationError` 401 · `NotFoundError` 404 · `PayloadTooLargeError` 413. | |

### Conventions
- **Errors:** a service raises a `DomainError`; `main.py` turns it into `{"detail": message}`
  with the right status code (the same shape FastAPI uses for its own 422s).
  Something that belongs to another company is a **404, not a 403**, so ids can't be probed.
- **Validation:** shape and size rules live in the Pydantic schemas (so bad input is a clean 422
  and never reaches the database as a 500). Rules that need the database or other state live in services.
- **Transactions:** one session per request (`get_db`); a service commits when it has finished
  a unit of work, and removes any file it wrote if the commit fails.
- **Uploads:** only `services/storage.py` touches the filesystem. Pictures are public static files
  under `uploads/profile_pictures/`; resumes are private and only streamed after an ownership
  check. A stored resume path can never point outside its folder.
- **Search text** is escaped (`utils/text.like_pattern`) so `%` and `_` are literal.

### Following one request: "apply to a job"
1. `POST /jobs/12/apply` → `routers/job_routes.py::apply_to_job` (also runs `get_current_student`).
2. It calls `application_service.apply_to_job(db, student, 12, content_type, file)`.
3. The service loads the job (`job_service.get_job` → `NotFoundError`), checks the deadline and
   duplicates (`BadRequestError`), saves the PDF through `storage.save_resume`, inserts the row.
4. The router returns `ApplicationOut.from_application(...)`. Any `DomainError` becomes JSON in `main.py`.

### Adding a feature (checklist)
1. Table change? Edit/add a model, import it in `models/__init__.py`, run `python init_db.py`.
2. Add request/response models in the right `schemas/` module and export them in `schemas/__init__.py`.
3. Put the logic in a `services/` function (take the MongoDB `db` and plain values; raise `DomainError`).
4. Add a thin route in `routers/`.
5. Write tests, add the endpoint to `tests/test_api_contract.py`, and update the guide in `docs/`.

## Frontend (React + Vite)

```
pages/ , components/ , context/  ─►  services/  ─►  api/client.js  ─►  backend
```

- **`api/client.js`** is the only file that knows about Axios. It sets the base URL
  (`VITE_API_URL`), sends the session cookie, and turns every failure into an `ApiError`
  (`status`, `message`, `networkError`), including errors that arrive as a Blob.
- **`services/`** has one module per area (`jobService`, `studentService`, `companyService`, ...).
  Each function makes one call and returns the **data** (not an Axios response). Pages never
  call the API, build `FormData` or read `err.response`.
- **`pages/`** are route-level screens; **`components/`** are reusable UI; **`context/`** holds
  the logged-in student/company; **`utils/`** has formatting and `errorMessage`.

## Tests
- Backend: `python -m pytest` (needs the `p05_handshake_test` database, see the README).
- Frontend: `npm test` (architecture checks).

## The assistant (Part B and C)
```
routers/assistant_routes.py     POST /assistant/chat, /assistant/confirm   (HTTP only)
services/assistant_service.py   per-student conversation memory + web confirmation hand-off
agent.py                        run_assistant(): the hand-built loop, iteration ceiling, repair path,
                                injection wrapper, confirmation gate (no agent framework)
assistant_tools.py              the five tool schemas + implementations (always return a string)
confirmation.py                 confirm_action(tool_name, arguments, auto_approve=False)
model_client.py                 ModelClient.complete(messages, tools) + OllamaModelClient:
                                the ONLY code that talks to Ollama
```
Tools run inside the backend and call the **services directly** (not the HTTP API). They catch every
exception and return a string. `save_job_or_event` uses `saved_service.save_job` for jobs and the
existing `event_service.register_for_event` for events, so eligibility and duplicate rules are the
same as in the UI. Which tool does what, and what each returns, is in `assistant_tools.py`.

How a gated call flows on the web: the loop asks `confirm_action`; the web approver raises
`ConfirmationRequired`; the loop pauses and `/assistant/chat` returns a `pending_action`; the student
answers via `/assistant/confirm`; `resume_assistant` runs or cancels the call and the model answers.
