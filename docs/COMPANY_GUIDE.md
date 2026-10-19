# Handshake — Company Guide

**Lab 1, Pair 05** · Company persona · React + FastAPI + MySQL

This guide covers everything a company can do, the rules the app enforces, and
the API behind each screen. Interactive API docs (Swagger UI) are always
available at `http://127.0.0.1:9050/docs` while the backend is running.

| | |
|---|---|
| App (frontend) | `http://localhost:9051/company` |
| API (backend) | `http://127.0.0.1:9050` |
| Authentication | Session cookie (set on login/signup, cleared on logout) |
| Test login | `jamie25@green.com` / `Password123!` (every seeded account uses `Password123!`) |

---

## 1. What a company can do

| Screen | Path | What it does |
|---|---|---|
| Sign up | `/company/signup` | Create an account with company name, email, password, location |
| Log in | `/company/login` | Start a session; lands on Jobs |
| Jobs | `/company/jobs` | Post a job; see your postings with applicant counts |
| Applicants | `/company/jobs/:id/applicants` | Review applicants, set their status, preview resumes |
| Students | `/company/students` | Search students by name, college, major or skill |
| Student profile | `/company/students/:id` | A student's profile (contact details only for your applicants/registrants) |
| Events | `/company/events` | Post an event; see your events with registration counts |
| Registrations | `/company/events/:id/registrations` | Who registered for an event |
| Profile | `/company/profile` | Edit company details; upload a logo |

Every page except sign up and log in requires you to be logged in as a company.
Visiting one while logged out redirects to the login page.

**Navigation:** the public home page is `/` (choose student or employer). Once logged
in, the top bar links to Jobs, Students and Events. The menu under your company
name holds *Company profile* and *Log out*. Your logo (or its initial) appears
next to the name.

---

## 2. Walkthrough

### Sign up and profile
- Sign up needs a **company name, email and password (8+ characters)**; the
  form also asks for a location. Signing up logs you in and opens your Profile.
- Emails are unique (*"Email already registered"*).
- On the Profile page you can edit name, email, location, contact information
  and description, and upload a logo.

| Field | Rule |
|---|---|
| Name, email | Required — cannot be blank |
| Name | Up to 150 characters |
| Location | Up to 120 characters |
| Contact information | Up to 255 characters |
| Logo | PNG or JPEG, up to **2 MB**, checked by the file's actual contents |

### Posting a job
Required: **title** and **category** (full time, part time, on campus,
internship). Optional: posting date, deadline, location, salary, description.

| Field | Rule |
|---|---|
| Title | 1–150 characters; surrounding spaces are trimmed; spaces-only is rejected |
| Posting date | Defaults to today when left blank |
| Deadline | Cannot be before the posting date |
| Salary | 0 to 99,999,999.99, at most 2 decimal places |
| Location | Up to 120 characters |

Your postings are listed with the number of applicants for each. Students see a
new job in search straight away.

### Reviewing applicants
Open **View applicants** on a job.
- Each row shows the student, college, major, date applied, status and a
  resume button.
- **Status** is **Pending**, **Reviewed** or **Declined**. Change it with the
  dropdown on the row; students see the new status in *My Applications*. The
  list can be filtered by status.
- **Preview** opens the resume PDF below the table (click *Close preview* to
  hide it). It is disabled — with a tooltip — when no resume file exists, which
  is the case for the seeded demo applications.
- Click a student's name to open their profile.

### Browsing students
Search by **name or college**, **major**, and **skill**; the filters combine.
Skill is a substring match on the student's skills list, so *"Java"* also
matches *"JavaScript"*.

**Contact details are protected.** On a student's profile you always see their
public details (name, college, major, graduation year, city, picture, degree,
career objective, skills). Their **email and phone are shown only if the
student applied to one of your jobs or registered for one of your events**;
otherwise the page says so and shows neither. Date of birth and CGPA are never
shown to companies.

### Posting events
Required: **name** and **date**. Optional: time, location, description,
eligibility.

| Field | Rule |
|---|---|
| Name | 1–150 characters; spaces trimmed; spaces-only is rejected |
| Date | Today or later (past dates are rejected) |
| Time | Optional, `HH:MM` |
| Eligibility | A specific major, or leave blank for **All majors** (up to 255 characters) |

Events are listed in date order with how many students registered. Open
**View registrations** to see who signed up. Students can register only if the
event is open to all majors or the major matches theirs.

---

## 3. API reference

All endpoints below require a logged-in **company** session. Send the session
cookie with every request (the frontend uses `withCredentials: true`). Errors
use the shape `{"detail": "message"}`; validation errors (422) use a list under
`detail`.

**Ownership:** anything that belongs to another company is reported as
**404 "not found"**, not 403 — a company cannot tell whether another company's
job, application or event exists.

### Authentication

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| POST | `/auth/company/signup` | `name`, `email`, `password` (8+), optional `location`, `description`, `contact_info` | 201 + company summary; logs you in | 400 email taken · 422 invalid |
| POST | `/auth/company/login` | `email`, `password` | 200 + company summary | 401 invalid credentials |
| POST | `/auth/logout` | — | 200 `{"message": "Logged out"}` | — |
| GET | `/auth/me` | — | 200 `{"role", "user"}` | 401 not logged in |

### Profile — `/companies/me`

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| GET | `/companies/me/profile` | — | 200 full profile | 401 |
| PUT | `/companies/me/profile` | any subset of `name`, `email`, `location`, `description`, `contact_info` | 200 updated profile | 400 blank name/email or email taken · 422 too long |
| POST | `/companies/me/profile-picture` | `multipart/form-data`, field `picture` | 200 updated profile | 400 not PNG/JPEG · 413 over 2 MB |

```json
// GET /companies/me/profile
{ "id": 1, "name": "Anderson-Collins", "email": "jamie25@green.com",
  "location": "Santa Clara", "description": "Open-source scalable hub",
  "contact_info": "983.851.7439x5117", "profile_picture": null }
```

### Jobs

| Method | Path | Body / Query | Success | Errors |
|---|---|---|---|---|
| POST | `/companies/me/jobs` | `title`, `category`; optional `posting_date`, `deadline`, `location`, `salary`, `description` | 201 job with `applicant_count: 0` | 422 |
| GET | `/companies/me/jobs` | — | 200 your jobs, newest first, with `applicant_count` | — |

```json
// GET /companies/me/jobs  (first item)
{ "id": 219, "title": "Bonds trader", "category": "internship",
  "posting_date": "2026-09-27", "deadline": "2026-10-13", "location": "San Jose",
  "salary": "81556.00", "description": "…", "applicant_count": 5 }
```

### Applicants

| Method | Path | Body / Query | Success | Errors |
|---|---|---|---|---|
| GET | `/companies/me/jobs/{job_id}/applications` | `status` (`Pending` \| `Reviewed` \| `Declined`) | 200 applicants, newest first | 404 not your job · 422 bad status |
| PUT | `/companies/me/applications/{application_id}/status` | `{"status": "Reviewed"}` | 200 updated applicant | 404 not your application · 422 bad status |
| GET | `/companies/me/applications/{application_id}/resume` | — | 200 the PDF, shown inline | 404 not yours, or no file on record |

```json
// GET /companies/me/jobs/219/applications  (first item)
{ "application_id": 1284, "status": "Pending", "applied_date": "2026-09-29T05:46:13",
  "resume_available": false,
  "student": { "id": 196, "name": "Don Fox", "college_name": "Johnson and Sons University",
               "major": "Electrical Engineering", "graduation_year": 2026,
               "city": "San Jose", "profile_picture": null } }
```

`resume_available` is `false` when there is no resume file to preview.
The resume endpoint returns the file only after confirming the application
belongs to one of your jobs. It sends `Content-Disposition: inline` and
`X-Content-Type-Options: nosniff`.

### Students

| Method | Path | Query | Success | Errors |
|---|---|---|---|---|
| GET | `/companies/me/students` | `q` (name or college), `major`, `skill` — each ≤100 chars, combined with AND | 200 list, A→Z, includes `skills` | 422 |
| GET | `/companies/me/students/{student_id}` | — | 200 profile with `contact_visible` | 404 |

In search text, `%` and `_` are matched literally.

```json
// GET /companies/me/students/1   (student who has not applied to / registered with you)
{ "id": 1, "name": "Natalie Pope", "college_name": "Williams, Moore and Watson University",
  "major": "Mechanical Engineering", "graduation_year": 2027, "city": "Palo Alto",
  "profile_picture": null, "degree": "MS", "career_objective": "…",
  "skills": "Docker, FastAPI, Python",
  "email": null, "phone": null, "contact_visible": false }
```

When `contact_visible` is `true`, `email` and `phone` are filled in.

### Events

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| POST | `/companies/me/events` | `name`, `date`; optional `time`, `location`, `description`, `eligibility` | 201 event with `registration_count: 0`; blank eligibility is stored as `"All majors"` | 422 |
| GET | `/companies/me/events` | — | 200 your events in date order, with `registration_count` | — |
| GET | `/companies/me/events/{event_id}/registrations` | — | 200 `[{registration_id, registered_at, student}]` | 404 not your event |

---

## 4. Errors at a glance

| Status | Meaning | Typical cause |
|---|---|---|
| 400 | Request understood but not allowed | Duplicate email, blank required field |
| 401 | Not logged in as a company | No session, or logged in as a student — `"Not logged in as a company"` |
| 404 | Not found **or not yours** | Wrong id, or another company's job / application / event |
| 413 | Too large | Logo over 2 MB |
| 422 | Validation failed | Empty title, negative salary, deadline before posting date, past event date, unknown status |

---

## 5. Known limitations

- **One login cookie is shared by students and companies.** Logging in as a
  student in the same browser logs the company out. Use a private window to be
  both at once.
- **Seeded demo applications have no resume file**, so *Preview* is disabled for
  them. Only resumes uploaded through the app can be previewed.
- **The resume's file type is taken from what the browser declared** when the
  student uploaded it; the file's bytes are not verified as a real PDF.
- **Skill search is substring-based** (skills are stored as one comma-separated
  text field).
- Jobs and events cannot be edited or deleted after posting — the lab's
  feature list only requires posting and viewing.
- No pagination: lists return everything that matches.
