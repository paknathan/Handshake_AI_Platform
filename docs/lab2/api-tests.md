# API tests through the gateway

Every request below goes to the gateway (`http://localhost:9050/api`), which routes it to the service that owns the
path. Run `make up` first. `make smoke` runs the same flow automatically (37 checks); this file is for doing it by hand.

**Apply, replace a resume and register answer `202 Accepted`:** the request is queued on Kafka and a worker writes it a moment
later (milliseconds), so a list fetched in the same instant may not show it yet.

```bash
API=http://localhost:9050/api
J=/tmp/p05.cookies     # the session cookie jar (one "browser")
```

| Step | Request | Served by |
|---|---|---|
| Health of the gateway and every service | `curl $API/../health` and `curl localhost:9054/health` … `9059` | gateway, each service |
| Sign up a student | `curl -c $J -X POST $API/auth/student/signup -H 'content-type: application/json' -d '{"name":"Ada","email":"ada@example.com","password":"Password123!"}'` | student-svc |
| Log in | `curl -c $J -X POST $API/auth/student/login -H 'content-type: application/json' -d '{"email":"ada@example.com","password":"Password123!"}'` | student-svc |
| Search jobs | `curl -b $J "$API/jobs?category=internship&city=San%20Jose"` | job-svc |
| Job details | `curl -b $J $API/jobs/1` | job-svc |
| Search with more filters (what the assistant uses) | `curl -b $J "$API/jobs?category=internship&city=San%20Jose&min_salary=50000&skills=python&open_only=true&order=deadline&limit=5"` | job-svc |
| Save a job | `curl -b $J -X POST $API/jobs/1/save` | job-svc |
| Apply with a resume | `curl -b $J -X POST $API/jobs/1/apply -F resume=@resume.pdf` | application-svc |
| My applications | `curl -b $J $API/students/me/applications` | application-svc |
| Replace a resume (202) | `curl -b $J -X PUT $API/students/me/applications/1/resume -F resume=@new.pdf` | application-svc |
| My notifications (made by the notification worker) | `curl -b $J $API/students/me/notifications` | student-svc |
| Search events | `curl -b $J "$API/events?q=career&city=San%20Jose&major=Computer%20Science&date_from=2026-11-10&limit=5"` | event-svc |
| Register for an event | `curl -b $J -X POST $API/events/1/register` | event-svc |
| My registrations | `curl -b $J $API/students/me/registrations` | event-svc |
| Save preferences | `curl -b $J -X PUT $API/students/me/preferences -H 'content-type: application/json' -d '{"job_categories":["internship"]}'` | student-svc |
| Ask the assistant | `curl -b $J -X POST $API/assistant/chat -H 'content-type: application/json' -d '{"message":"Find internships in San Jose"}'` | assistant-svc |
| Log out | `curl -b $J -X POST $API/auth/logout` | student-svc |

A company session is the same with `/auth/company/signup` and `/auth/company/login`, then
`/companies/me/profile` (company-svc), `/companies/me/jobs` (job-svc), `/companies/me/jobs/1/applications` and
`/companies/me/applications/1/resume` and `PUT /companies/me/applications/1/status` (application-svc; a status change notifies the student), `/companies/me/events` (event-svc).

The full list of endpoints is `docs/openapi.json` (generated from the all-in-one app).
