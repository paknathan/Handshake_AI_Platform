# Handshake — Student Guide

**Lab 1, Pair 05** · Student persona · React + FastAPI + MySQL

This guide covers everything a student can do, the rules the app enforces, and
the API behind each screen. Interactive API docs (Swagger UI) are always
available at `http://127.0.0.1:9050/docs` while the backend is running.

| | |
|---|---|
| App (frontend) | `http://localhost:9051/student` |
| API (backend) | `http://127.0.0.1:9050` |
| Authentication | Session cookie (set on login/signup, cleared on logout) |
| Test login | `frontend.tester@example.com` / `Password123!` (every seeded account uses `Password123!`) |

---

## 1. What a student can do

| Screen | Path | What it does |
|---|---|---|
| Sign up | `/student/signup` | Create an account with name, email, password, college |
| Log in | `/student/login` | Start a session; lands on Home |
| Home | `/student/home` | Dashboard with the AI Assistant chat panel |
| Profile | `/student/profile` | View and edit your profile; upload a profile picture |
| Jobs | `/student/jobs` | Search jobs by title/company; filter by category and city |
| Job details | `/student/jobs/:id` | Full job and company info; apply with a PDF resume |
| My Applications | `/student/applications` | See your applications and their status; filter by status |
| Events | `/student/events` | Browse upcoming events by date; search by name |
| Event details | `/student/events/:id` | Event info; register if eligible |
| My Registrations | `/student/registrations` | Events you registered for |
| Preferences | `/student/preferences` | Save your preferred job types, cities, keywords, salary and event interests |
| Students | `/student/students` | Browse and search other students; open their public profile |

Every page except sign up and log in requires you to be logged in as a student.
Visiting one while logged out redirects to the login page.

**Navigation:** the public home page is `/` (choose student or employer). Once logged
in, the top bar links to Home, Jobs, Events, Students, Applications and
Registrations, and has a job search box. The menu under your name holds
*My profile*, *Preferences* and *Log out*. On the Jobs page, clicking a job shows
its details in a panel beside the list (on small screens it opens the full page).

---

## 2. Walkthrough

### Sign up and log in
- Sign up needs a **name, email and password (8+ characters)**; the form also
  asks for your college name (optional). Signing up also logs you in and takes
  you to your Profile.
- Emails are unique. Reusing one shows *"Email already registered"*.
- Everything else (date of birth, major, skills, …) is filled in later on the
  Profile page.
- A wrong email or password shows *"Invalid email or password"*.

### Profile
Editable fields: name, email, date of birth, city, state, country, college,
degree, major, graduation year, CGPA, phone, career objective, experience,
skills (comma-separated, e.g. `Python, SQL`).

| Field | Rule |
|---|---|
| Name, email | Required — cannot be blank |
| Email | Must be a valid address and not used by another account |
| City / state / country | Up to 80 characters |
| College / degree / major | Up to 150 / 100 / 100 characters |
| Graduation year | 1950–2100 |
| CGPA | 0–4.0 (assumes a 4.0 scale) |
| Phone | Up to 20 characters |
| Blank optional fields | Saved as empty (not as an error) |

**Profile picture:** PNG or JPEG, up to **2 MB**. The server checks the file's
actual contents, not just its name or declared type, so a renamed text file is
rejected. Uploading a new picture deletes the old one.

### Searching jobs
- **Search box** matches the job title *or* the company name.
- **Category:** full time, part time, on campus, internship.
- **City** matches the job location (partial match).
- Results are newest-posted first, and show title, company, location,
  category, salary and deadline.

### Applying
Open a job and choose a **PDF** resume, then click **Apply**.

| Situation | Result |
|---|---|
| First application, PDF, before the deadline | Created with status **Pending** |
| Already applied to this job | *"You already applied to this job"* |
| Deadline has passed | *"Application deadline has passed"* |
| File is not a PDF (checked by its contents, not just its name) | *"Resume must be a PDF file"* |
| File over 10 MB | *"Resume must be 10 MB or smaller"* (413) |

### My Applications
Shows each application with job, company, date applied and status
(**Pending**, **Reviewed** or **Declined**). The status is set by the company.
Use the dropdown to filter by status.

### Events
- Only **upcoming** events are listed, soonest first. Search matches the event name.
- **Eligibility:** an event is either open to **All majors** or to one specific
  major. You can register only if the event is open to all, or its major matches
  *your* profile major exactly. Otherwise: *"Not eligible -- this event
  requires major '…'"*. Set your major on your Profile first.
- Registering twice is blocked (*"Already registered for this event"*).

### Browsing other students
The Students page searches by name or college and filters by major.
You can open a student's public profile. **What you can see about another
student:** name, college, major, graduation year, city, picture, degree, career
objective and skills. **Never shown:** email, phone, date of birth, CGPA.

### Preferences
Tell the app what you're looking for, so the AI Assistant can use it when you
ask for things like *"an internship in my city"*.

| Preference | Notes |
|---|---|
| Job types | Any of full time, part time, on campus, internship |
| Cities, roles/keywords | Add each value on its own (Enter or **Add**), shown as removable chips. Up to **10** each, **80** characters per value. Blanks and duplicates are dropped. |
| Minimum salary | 0 to 99,999,999.99, at most 2 decimal places |
| Remote work | No preference, open to remote, or on-site only |
| Event cities, event keywords | Same rules as above |

**Save preferences** replaces everything you had before, so anything you
removed stays removed. **Clear all** deletes them. Text you typed in a box but
didn't add is added automatically when you click away or press Save. If nothing
is saved, the page says so, and the assistant will too.

### AI Assistant (Home page)
Ask about jobs and events in plain English ("Find an internship in my city", "Make it higher
paying"). The assistant searches the real data with its tools and never invents postings. If it
wants to **save a job or register you for an event** it first shows an *Approve / Decline* bar;
nothing changes until you answer. Declining makes it acknowledge and stop, it does not retry.

---

## 3. API reference

All endpoints below require a logged-in **student** session unless marked
*public*. Send the session cookie with every request (the frontend does this
with `withCredentials: true`). Errors use the shape `{"detail": "message"}`;
validation errors (422) use a list under `detail` (see §4).

### Authentication

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| POST | `/auth/student/signup` | `name`, `email`, `password` (8+), optional `college_name`, `date_of_birth`, `city`, `state`, `country`, `degree`, `major`, `graduation_year` | 201 + student summary; logs you in | 400 email taken · 422 invalid |
| POST | `/auth/student/login` | `email`, `password` | 200 + student summary | 401 invalid credentials |
| POST | `/auth/logout` | — | 200 `{"message": "Logged out"}` | — |
| GET | `/auth/me` | — | 200 `{"role", "user"}` | 401 not logged in |

```json
// GET /auth/me
{ "role": "student",
  "user": { "id": 205, "name": "Frontend Tester", "email": "frontend.tester@example.com",
            "college_name": "SJSU", "city": "San Jose", "major": null,
            "profile_picture": null } }
```

### Profile

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| GET | `/students/me/profile` | — | 200 full profile (no password hash) | 401 |
| PUT | `/students/me/profile` | any subset of the editable fields | 200 updated profile | 400 blank name/email or email taken · 422 out-of-range value |
| POST | `/students/me/profile-picture` | `multipart/form-data`, field `picture` | 200 updated profile | 400 not PNG/JPEG · 413 over 2 MB |

Only the fields you send are changed. An explicit `null` clears an optional
field but is rejected for `name` and `email`.

### Jobs

| Method | Path | Query | Success | Errors |
|---|---|---|---|---|
| GET | `/jobs` | `q`, `category` (`full_time` \| `part_time` \| `on_campus` \| `internship`), `city` | 200 list | 422 unknown category |
| GET | `/jobs/{job_id}` | — | 200 job + company info | 404 |
| POST | `/jobs/{job_id}/apply` | `multipart/form-data`, field `resume` (PDF) | 201 application | 400 deadline / duplicate / not PDF · 404 · 413 over 10 MB |

```json
// GET /jobs/219
{ "id": 219, "title": "Bonds trader", "company_name": "Anderson-Collins",
  "location": "San Jose", "category": "internship", "salary": "81556.00",
  "deadline": "2026-10-13", "posting_date": "2026-09-27",
  "description": "…", "company_description": "Open-source scalable hub",
  "company_contact_info": "983.851.7439x5117" }
```

### Applications

| Method | Path | Query | Success |
|---|---|---|---|
| GET | `/students/me/applications` | `status` (`Pending` \| `Reviewed` \| `Declined`) | 200 list, newest first; 422 for any other status |

Each item: `id`, `job_id`, `job_title`, `company_name`, `status`,
`applied_date`, `resume_path`.

### Events

| Method | Path | Query | Success | Errors |
|---|---|---|---|---|
| GET | `/events` | `q` | 200 upcoming events, soonest first | — |
| GET | `/events/{event_id}` | — | 200 event + description | 404 |
| POST | `/events/{event_id}/register` | — | 201 registration | 400 not eligible / already registered · 404 |
| GET | `/students/me/registrations` | — | 200 your registrations | — |

```json
// GET /events?q=Info  (first item)
{ "id": 83, "name": "Function-based value-added hub Info Session",
  "company_name": "Lee, Lynch and Estrada", "date": "2026-10-05",
  "time": "12:15:00", "location": "San Jose", "eligibility": "Computer Science" }
```

### Student directory

| Method | Path | Query | Success | Errors |
|---|---|---|---|---|
| GET | `/students` | `q` (name or college, ≤100 chars), `major` (partial) | 200 list, A→Z by name | 422 |
| GET | `/students/{student_id}` | — | 200 public profile | 404 |

In `q`, the characters `%` and `_` are matched literally, not as wildcards.

### Preferences

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| GET | `/students/me/preferences` | — | 200 your preferences. **Always 200**: when nothing is saved, `has_preferences` is `false` and every list is empty. | 401 |
| PUT | `/students/me/preferences` | `job_categories`, `job_cities`, `job_keywords`, `min_salary`, `remote_ok`, `event_cities`, `event_keywords` (all optional) | 200 the saved preferences. **Replaces everything**: any field you leave out is reset to empty. | 422 invalid value |
| DELETE | `/students/me/preferences` | — | 204, empty body. Safe to repeat. | 401 |

| Field | Type and rule |
|---|---|
| `job_categories` | List of `full_time` \| `part_time` \| `on_campus` \| `internship` |
| `job_cities`, `job_keywords`, `event_cities`, `event_keywords` | List of text. Max 10 items after cleaning, each up to 80 characters. Items are trimmed; blanks and case-insensitive duplicates are dropped. `null` counts as empty. |
| `min_salary` | Number from 0 to 99,999,999.99, at most 2 decimals, or `null` |
| `remote_ok` | `true`, `false` or `null` (no preference). Must be a real boolean, not `"yes"` or `1`. |

`has_preferences` is `true` if at least one field has a value. Note that a
salary of `0` and `remote_ok: false` both count as saved preferences. Whose
preferences you get is decided by your login: a `student_id` in the body is ignored.

```json
// GET /students/me/preferences
{ "has_preferences": true,
  "job_categories": ["internship", "part_time"],
  "job_cities": ["San Jose", "Washington, D.C."],
  "job_keywords": ["data science"],
  "min_salary": "45000.00", "remote_ok": true,
  "event_cities": ["Palo Alto"], "event_keywords": ["career fair"],
  "updated_at": "2026-10-19T01:04:41" }
```

### AI Assistant

| Method | Path | Body | Success |
|---|---|---|---|
| POST | `/assistant/chat` | `{"message": "…"}` (1–2000 chars) | 200 `{"reply": "…", "pending_action": null}`. When the assistant wants to save a job / register for an event, `pending_action` is `{"tool_name": "save_job_or_event", "arguments": {"item_type": "job", "item_id": 7}}` and nothing has changed yet. 400 if a previous action is still unanswered |
| POST | `/assistant/confirm` | `{"approved": true}` or `false` | 200 same shape as `/assistant/chat` (the assistant's follow-up). 400 if nothing is pending |

Both need a student login (401 otherwise). Conversation memory is kept per student on the server
(it is lost when the backend restarts).

---

## 4. Errors at a glance

| Status | Meaning | Typical cause |
|---|---|---|
| 400 | Request understood but not allowed | Duplicate email, duplicate application, past deadline, not eligible |
| 401 | Not logged in as a student | No session, expired session, or logged in as a company — `"Not logged in as a student"` |
| 404 | Not found | Job, event or student id doesn't exist |
| 413 | Too large | Profile picture over 2 MB |
| 422 | Validation failed | Bad email, out-of-range number, unknown enum value |

A 422 looks like this (note `detail` is a **list**, unlike the others):

```json
{ "detail": [ { "loc": ["query", "category"],
                "msg": "Input should be 'full_time', 'part_time', 'on_campus' or 'internship'" } ] }
```

---

## 5. Known limitations

- **One login cookie is shared by students and companies.** Logging in as a
  company in the same browser logs the student out. Use a private window to be
  both at once.
- **Seeded applications have no resume file** — their resume path is a
  placeholder. Only resumes uploaded through the app exist on disk.
- **Assistant conversations are kept in server memory**, per student; restarting the backend clears them.
- Job search is a plain substring match; there is no ranking or pagination.
- **Preferences are read by the assistant** (`get_student_preferences`); the Jobs and Events
  pages do not filter by them automatically.
