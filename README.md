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

## Status: Week 2 (student side built)

Week 1 set up the scaffold (repo structure, DB connection, model client stub).
Week 2 picked up from the auth work and built out the whole student side, in
three steps:

1. **Models, seed generator, table init** — SQL models, `seed_generator.py`
   (seeded with `SEED=5`, cities limited to the CITY_SET above, fake data
   generated with Faker), and `init_db.py` to create tables.
2. **Session-based auth** — signup / login / logout / me, using cookie
   sessions (Starlette `SessionMiddleware`).
3. **Student endpoints and UI** — the five student features below, backend
   first, then the real React UI on top.

**Not done yet**
- **Company side** — `/company` is still a placeholder page. Next up: job
  posting dashboard and reviewing applications.
- **AI assistant agent loop** — `model_client.py` is still the Week 1 stub;
  this comes after the company side. The chat box on the student dashboard
  and `POST /assistant/chat` exist, but the endpoint returns a fixed
  placeholder reply until the agent loop replaces it.
- **Student profile UI** — the backend is done, but the profile page still
  needs finishing touches.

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
- Placeholder only (planned for a later step).

## Testing

Every student endpoint was tested by hand against the running backend, and the
UI was clicked through live in the browser with a real test account (not just
the API docs). Endpoint checks covered: sign up, view profile, update profile
and confirm the change persisted, job search with no filters, filter by city,
filter by category, apply with a real PDF (confirmed saved to disk), duplicate
apply, non-PDF upload, browse events, eligible and ineligible event
registration, and duplicate registration.

**Bug found during testing:** passing an invalid category value to job search
silently returned an empty list instead of an error saying the category was
invalid. See the tests section of the repo logs for details.

## Project structure

```
backend/
  main.py            FastAPI app, CORS + session middleware, router wiring, /health
  db.py              MySQL connection
  init_db.py         Creates tables
  seed_generator.py  Generates seed data (SEED=5, CITY_SET above)
  models/            Database models
  schemas.py         Request/response schemas
  routers/           auth_router, student_router, assistant_router (stub); company router to come
  auth.py            Signup/login/logout/me
  model_client.py    Ollama client stub (agent loop not yet built)
  requirements.txt
frontend/
  index.html         Loads Bootstrap 5.3.3 from CDN (chosen over Tailwind for simplicity)
  src/
    main.jsx, App.jsx   Routing: /student/*, /company (placeholder)
    api/                API client
    components/         ProtectedRoute, AssistantChat, Avatar
    utils/              assetUrl, errorMessage
    context/            Auth/session state
    pages/              StudentHome, CompanyHome, student pages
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
