# Handshake Lab 1 — Pair 05

Distributed Systems for Data Engineering — Lab 1: Handshake-style recruiting
platform (React + FastAPI + MySQL) plus a hand-built AI assistant agent loop.

## Pair parameters

| Parameter | Value |
|---|---|
| PAIR | 05 |
| PORT_BASE | 9050 (9000 + 05 × 10) |
| Database prefix | p05 |
| SEED | 5 |
| CITY_SET | San Jose, Santa Clara, Palo Alto |

## Port allocation

The lab spec only defines PORT_BASE; the split below across services is
this repo's own convention, not something the assignment specifies.

| Service | Port |
|---|---|
| FastAPI backend | 9050 (PORT_BASE) |
| React frontend (Vite dev server) | 9051 |
| MySQL | 9052 → container's 3306 |

## Status

**Done:** the scaffold, models and seed data, session auth, the whole **student side**
(jobs, applications, events, directory, profile + picture, preferences), the whole
**company side** (profile + logo, job postings, applicants with status and resume
preview, students tab, events), input validation, a backend test suite and frontend
architecture checks. A guide for each persona is in [docs/](docs/).

**In progress / not done**
- **Part B, the AI assistant** (Nathan: `backend/model_client.py`, `agent.py`,
  `assistant_tools.py`). `POST /assistant/chat` returns a fixed reply until the
  agent loop replaces it. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how
  tools should read data through the service layer.
- **Part C**: confirmation gate, prompt-injection defence, reliability table.
- **Deliverables**: `AI_USE.md`, `METRICS.md`, `RUN_LOG.txt`, the report PDF, the
  recording and the `lab1` tag.

## Features implemented

### Student backend (five features)
1. **View and update profile**
2. **Search and filter jobs** — by title/company, category, and city
3. **Apply to a job with resume upload** (PDF only; saved to disk)
4. **Track applications by status**
5. **Browse and register for events** — registration is checked against event
   eligibility (e.g. major)

### Student directory, profile picture, and assistant chat
- **Browse students** — `GET /students` searches by name or college and
  filters by major; `GET /students/{id}` shows another student's public
  profile. Email, phone, and date of birth are never returned for other
  students.
- **Profile picture** — `POST /students/me/profile-picture` accepts PNG or
  JPEG up to 2 MB (checked by file signature, not just content type). Only the
  `uploads/profile_pictures/` folder is served statically; resumes under
  `uploads/resumes/` are not publicly reachable.
- **AI assistant chat slot** — chat panel on the student dashboard
  (`/student/home`), posting to `POST /assistant/chat` (stub, see above).
- **Profile update hardening** — duplicate email returns 400, blank optional
  fields are saved as empty, and `graduation_year` (1950–2100) and `cgpa`
  (0–4.0) are range-checked.

### Validation rules
- Applying twice to the same job is blocked.
- Non-PDF resume uploads are rejected.
- Registering for an event you're not eligible for (mismatched major) is
  rejected with a clear error message.
- Duplicate event registration is blocked.

### Student UI
Real pages, replacing the Week 1 placeholders: **Sign up, Log in, Home
(dashboard with the assistant chat), Profile, Jobs, My Applications, Events,
My Registrations, Students, Log out.** The Jobs page lists
title, company, location, category, salary, and deadline with a *View* link.
Job categories in the seed data: internship, on campus, part time, full time.

### Company
Profile and logo, job postings, applicants (status + resume preview), students tab and
events. See [docs/COMPANY_GUIDE.md](docs/COMPANY_GUIDE.md); the student side is in
[docs/STUDENT_GUIDE.md](docs/STUDENT_GUIDE.md).

## Testing

**Backend** (pytest). The tests run the real app in-process against a *separate*
MySQL database, `p05_handshake_test`, so your development data is never touched.
One-time setup, then run:

```bash
docker exec p05_mysql mysql -uroot -pchangeme -e "CREATE DATABASE IF NOT EXISTS p05_handshake_test; GRANT ALL PRIVILEGES ON p05_handshake_test.* TO 'handshake'@'%'; FLUSH PRIVILEGES;"
cd backend && source venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest
```

The suite covers auth and input validation, profiles and picture uploads, jobs and
applications, events and registrations, the student directory, preferences, the whole
company side (including resume-preview path safety and who may see a student's contact
details), unit tests for the services and file storage, an **API contract** test (fails
if an endpoint is added, removed or renamed) and **architecture** tests (see below).
Uploaded test files go to a temporary folder.

**Frontend:** `cd frontend && npm test` runs the architecture checks (no extra install).
The UI was also clicked through in a browser against the running backend.

**Bugs the tests caught:** signup crashed with a 500 on over-long input; the student
application status filter accepted any value (now 422); a job title of only spaces was
saved as empty. Each is fixed and covered by a test.

## Project structure

Each layer only talks to the one below it (details in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)).

```
backend/
  main.py            App factory: middleware, routers, one domain-error handler, /health
  config.py          Settings from the environment (the only module that reads it)
  db.py              Engine, session, Base, get_db
  dependencies.py    get_current_student / get_current_company
  exceptions.py      Domain errors raised by services (400 / 401 / 404 / 413)
  routers/           HTTP only: auth, student, job, event, preferences, company, assistant
  services/          Business rules + database queries (no FastAPI): auth, student, job,
                     application, event, preferences, company, storage (uploads), security
  models/            SQLAlchemy tables
  schemas/           Pydantic request/response models, split by domain
  utils/             Small helpers (text)
  tests/             pytest suite (see Testing)
  init_db.py, seed_generator.py   Create tables / generate seed data (SEED=5)
  model_client.py, agent.py, assistant_tools.py   Part B (in progress)
frontend/
  src/
    api/             The one HTTP client (Axios), ApiError
    services/        Every backend call, one module per area (pages never call the API)
    pages/           Route-level screens (pages/student, pages/company)
    components/      Reusable UI (AppNavbar, Logo, AuthLayout, ListInput, ...)
    context/         Auth/session state
    utils/           Formatting and error helpers
    styles/          theme.css
  tests/             Architecture checks (npm test)
docs/                STUDENT_GUIDE, COMPANY_GUIDE, ARCHITECTURE
docker-compose.yml   MySQL container
.env.example         Environment template
AI_USE.md, METRICS.md, RUN_LOG.txt   Lab deliverables
```

## Setup

1. Copy `.env.example` to `.env` and adjust values if needed. The backend also
   reads `SESSION_SECRET_KEY` for signing session cookies (it falls back to a
   dev-only default; set your own).
2. `docker compose up -d` — starts MySQL on port 9052.
3. Backend:
   ```
   cd backend
   pip install -r requirements.txt
   python init_db.py          # create tables
   python seed_generator.py   # load seed data
   uvicorn main:app --reload --port 9050
   ```
   Check it's up: `http://localhost:9050/health`
   (returns `{"status": "ok", "pair": "05"}`)
4. Frontend:
   ```
   cd frontend
   npm install
   npm run dev
   ```
   Opens on `http://localhost:9051`. The student pages live under
   `http://localhost:9051/student`.
5. Ollama: make sure `ollama serve` is running and you've pulled a model,
   e.g. `ollama pull qwen3:8b`.

> The backend CORS config allows only `http://localhost:9051` with credentials,
> so run the frontend on that port for login sessions to work.

## Notes

- **Styling:** Bootstrap via CDN instead of Tailwind, to keep things simple for
  now. Easy to swap later.
- **Port conflicts:** if a service is already running on 9050–9052, a second
  start can fail or bind the wrong port. Check for stale processes (especially
  on 9052, MySQL) before restarting.
- Session cookies are `SameSite=Lax` with `https_only=False` for local
  development; set `https_only=True` once served over HTTPS.

## Team

Both partners commit directly to this repo. Tag `lab1` at submission time.
