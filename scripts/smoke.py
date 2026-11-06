#!/usr/bin/env python3
"""
Smoke test: one real request per service, through the gateway, then through each service directly.

    python scripts/smoke.py                         # against the local stack (make up)
    python scripts/smoke.py --base http://<load-balancer-host>/api
    python scripts/smoke.py --assistant             # also ask the assistant a question (needs Ollama)

Standard library only, so it runs anywhere (laptop, CI, a cloud shell). It creates its own
company, student, job and event (all named "Smoke ..."), so it works on an empty database; it
leaves those few records behind, so point a throwaway stack at it with MONGO_DB=p05_stack if you
want your real data untouched. Exit code 0 only if every check passed.
"""
import argparse
import datetime
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request
import uuid

PASSWORD = "Password123!"
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
PNG = b"\x89PNG\r\n\x1a\n" + b"A" * 200
SERVICE_PORTS = {"student": 9054, "company": 9055, "job": 9056, "application": 9057, "event": 9058, "assistant": 9059}

failures = []


def check(label: str, condition: bool, detail: str = "") -> None:
    print(f"{'ok  ' if condition else 'FAIL'} {label}{'' if condition else '  -> ' + detail}")
    if not condition:
        failures.append(label)


def eventually(label: str, fetch, ok, timeout: float = 20.0):
    """Applying and registering are asynchronous: the API says 202 and a Kafka worker writes a moment later. Wait for
    the result (and report how long it took, which is the delay a user would see)."""
    start = time.time()
    while True:
        status, body = fetch()
        elapsed = time.time() - start
        if ok(status, body):
            check(f"{label} (after {elapsed:.1f} s)", True)
            return body
        if elapsed > timeout:
            check(label, False, f"still not true after {timeout:.0f} s: {status} {str(body)[:150]}")
            return body
        time.sleep(0.25)


class Client:
    """One browser: its own cookie jar, so each Client is its own login."""

    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, method: str, path: str, body=None, files=None, absolute: str | None = None):
        url = absolute or f"{self.base}{path}"
        data, headers = None, {}
        if files is not None:
            boundary = uuid.uuid4().hex
            parts = b""
            for field, (filename, content, content_type) in files.items():
                parts += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{filename}\"\r\n"
                          f"Content-Type: {content_type}\r\n\r\n").encode() + content + b"\r\n"
            data = parts + f"--{boundary}--\r\n".encode()
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=60) as response:
                status, raw, ctype = response.status, response.read(), response.headers.get("Content-Type", "")
        except urllib.error.HTTPError as err:
            status, raw, ctype = err.code, err.read(), err.headers.get("Content-Type", "")
        except urllib.error.URLError as err:
            return 0, str(err.reason)
        return status, (json.loads(raw) if "json" in ctype and raw else raw)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--base", default="http://localhost:9050/api", help="gateway API base URL")
    parser.add_argument("--direct", default="http://localhost", help="host for the per-service ports (9054-9059); '' to skip")
    parser.add_argument("--assistant", action="store_true", help="also send one real question to the assistant (needs Ollama)")
    args = parser.parse_args()
    root = args.base.rsplit("/api", 1)[0]
    tag = uuid.uuid4().hex[:8]

    # ---- the gateway and every service answer
    status, body = Client(root).call("GET", "/health")
    check("gateway /health", status == 200 and body.get("service") == "gateway", f"{status} {body}")
    if args.direct:
        for name, port in SERVICE_PORTS.items():
            status, body = Client(root).call("GET", "/health", absolute=f"{args.direct}:{port}/health")
            check(f"{name}-svc /health (port {port})", status == 200 and body.get("service") == name, f"{status} {body}")
            if name == "assistant":
                platform = body.get("platform", {}) if isinstance(body, dict) else {}
                check("assistant-svc reaches the student, job and event services over HTTP",
                      platform.get("mode") == "http" and all(platform.get(n) == "ok" for n in ("student", "job", "event")), f"{platform}")

    # ---- company (company-svc, job-svc, event-svc)
    co = Client(args.base)
    status, body = co.call("POST", "/auth/company/signup", {"name": f"Smoke Co {tag}", "email": f"co.{tag}@example.com", "password": PASSWORD})
    check("company signup (student-svc /auth)", status == 201, f"{status} {body}")
    status, body = co.call("GET", "/companies/me/profile")
    check("company profile (company-svc)", status == 200 and body.get("name") == f"Smoke Co {tag}", f"{status} {body}")
    soon = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
    status, job = co.call("POST", "/companies/me/jobs", {"title": f"Smoke Job {tag}", "category": "internship", "location": "San Jose", "salary": 50000, "deadline": soon})
    check("company posts a job (job-svc)", status == 201, f"{status} {job}")
    status, event = co.call("POST", "/companies/me/events", {"name": f"Smoke Event {tag}", "date": soon, "eligibility": "All majors"})
    check("company posts an event (event-svc)", status == 201, f"{status} {event}")

    # ---- student: sign up, search, apply, register, picture, preferences
    st = Client(args.base)
    status, student = st.call("POST", "/auth/student/signup", {"name": f"Smoke Student {tag}", "email": f"st.{tag}@example.com", "password": PASSWORD, "major": "Computer Science"})
    check("student signup (student-svc)", status == 201, f"{status} {student}")
    status, found = st.call("GET", f"/jobs?q=Smoke%20Job%20{tag}")
    check("job search (job-svc)", status == 200 and [j["id"] for j in found] == [job["id"]], f"{status} {found}")
    status, detail = st.call("GET", f"/jobs/{job['id']}")
    check("job details (job-svc)", status == 200 and detail["company_name"] == f"Smoke Co {tag}", f"{status} {detail}")
    status, applied = st.call("POST", f"/jobs/{job['id']}/apply", files={"resume": ("resume.pdf", PDF, "application/pdf")})
    check("apply with a PDF resume: accepted and queued (application-svc)", status == 202 and applied["status"] == "Pending", f"{status} {applied}")
    eventually("the application worker stores it", lambda: st.call("GET", "/students/me/applications"),
               lambda status, mine: status == 200 and [a["id"] for a in mine] == [applied["id"]])
    status, again = st.call("POST", f"/jobs/{job['id']}/apply", files={"resume": ("resume.pdf", PDF, "application/pdf")})
    check("applying twice is refused", status == 400, f"{status} {again}")
    status, events = st.call("GET", f"/events?q=Smoke%20Event%20{tag}")
    check("event search (event-svc)", status == 200 and [e["id"] for e in events] == [event["id"]], f"{status} {events}")
    status, reg = st.call("POST", f"/events/{event['id']}/register")
    check("register for the event: accepted and queued (event-svc)", status == 202, f"{status} {reg}")
    eventually("the event worker stores the registration", lambda: st.call("GET", "/students/me/registrations"),
               lambda status, regs: status == 200 and [r["event_id"] for r in regs] == [event["id"]])
    status, prefs = st.call("PUT", "/students/me/preferences", {"job_categories": ["internship"], "job_cities": ["San Jose"]})
    check("save preferences (student-svc)", status == 200 and prefs["has_preferences"] is True, f"{status} {prefs}")
    status, pic = st.call("POST", "/students/me/profile-picture", files={"picture": ("me.png", PNG, "image/png")})
    check("upload a profile picture (student-svc, GridFS)", status == 200 and pic["profile_picture"], f"{status} {pic}")
    status, raw = Client(args.base).call("GET", f"/{pic['profile_picture']}")
    check("the picture is public", status == 200 and raw[:4] == PNG[:4], f"{status}")

    # ---- the company sees the result of the student's actions (data shared across services)
    status, rows = co.call("GET", f"/companies/me/jobs/{job['id']}/applications")
    check("company sees the applicant (application-svc)", status == 200 and len(rows) == 1, f"{status} {rows}")
    app_id = rows[0]["application_id"] if status == 200 and rows else 0
    status, updated = co.call("PUT", f"/companies/me/applications/{app_id}/status", {"status": "Reviewed"})
    check("company reviews the application", status == 200 and updated["status"] == "Reviewed", f"{status} {updated}")
    eventually("the notification worker notifies the student", lambda: st.call("GET", "/students/me/notifications"),
               lambda status, notes: status == 200 and len(notes) == 1 and "is now Reviewed" in notes[0]["message"])
    status, pdf = co.call("GET", f"/companies/me/applications/{app_id}/resume")
    check("company previews the resume from GridFS", status == 200 and pdf == PDF, f"{status}")
    new_pdf = PDF + b"%version-2"
    status, replaced = st.call("PUT", f"/students/me/applications/{app_id}/resume", files={"resume": ("v2.pdf", new_pdf, "application/pdf")})
    check("student replaces the resume: accepted and queued", status == 202, f"{status} {replaced}")
    eventually("the application worker swaps the resume", lambda: co.call("GET", f"/companies/me/applications/{app_id}/resume"),
               lambda status, body: status == 200 and body == new_pdf)
    status, jobs = co.call("GET", "/companies/me/jobs")
    check("job shows 1 applicant (job-svc reads application-svc's data)", status == 200 and jobs[0]["applicant_count"] == 1, f"{status} {jobs}")
    status, evs = co.call("GET", "/companies/me/events")
    check("event shows 1 registration (event-svc)", status == 200 and evs[0]["registration_count"] == 1, f"{status} {evs}")
    status, view = co.call("GET", f"/companies/me/students/{student['id']}")
    check("company views the student (company-svc), contact visible", status == 200 and view["contact_visible"] is True, f"{status} {view}")

    # ---- assistant-svc: reachable and enforcing login/role through the gateway
    status, body = Client(args.base).call("POST", "/assistant/chat", {"message": "hi"})
    check("assistant requires a login (assistant-svc)", status == 401, f"{status} {body}")
    status, body = co.call("POST", "/assistant/chat", {"message": "hi"})
    check("assistant is for students only", status == 401, f"{status} {body}")
    if args.assistant:
        status, body = st.call("POST", "/assistant/chat", {"message": "Hello! What can you help me with?"})
        check("assistant answers (needs Ollama)", status == 200 and bool(body.get("reply")), f"{status} {body}")
        if status == 200:
            print(f"     assistant: {body['reply'][:160]!r}")

    # ---- logout ends the server-side session
    status, _ = st.call("POST", "/auth/logout")
    check("logout", status == 200)
    status, _ = st.call("GET", "/students/me/profile")
    check("the old session no longer works", status == 401, str(status))

    print(f"\n{'SMOKE TEST PASSED' if not failures else 'SMOKE TEST FAILED: ' + ', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
