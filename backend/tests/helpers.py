"""Small factories used across the test files (plain functions, not fixtures)."""
import datetime
import uuid

PASSWORD = "Password123!"
PNG = b"\x89PNG\r\n\x1a\n" + b"A" * 200
JPEG = b"\xff\xd8\xff" + b"B" * 200
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"


def uid() -> str:
    return uuid.uuid4().hex[:10]


def future(days: int = 10) -> str:
    return (datetime.date.today() + datetime.timedelta(days=days)).isoformat()


def past(days: int = 10) -> str:
    return (datetime.date.today() - datetime.timedelta(days=days)).isoformat()


def signup_student(client, **overrides):
    """Sign up a new student on `client` (which then holds the login). Returns the response JSON plus credentials."""
    body = {"name": f"Student {uid()}", "email": f"s.{uid()}@example.com", "password": PASSWORD, "college_name": "Test U"}
    body.update(overrides)
    r = client.post("/auth/student/signup", json=body)
    assert r.status_code == 201, r.text
    return {**r.json(), "password": body["password"]}


def signup_company(client, **overrides):
    body = {"name": f"Company {uid()}", "email": f"c.{uid()}@example.com", "password": PASSWORD, "location": "San Jose"}
    body.update(overrides)
    r = client.post("/auth/company/signup", json=body)
    assert r.status_code == 201, r.text
    return {**r.json(), "password": body["password"]}


def student_client(make_client, **overrides):
    c = make_client()
    return c, signup_student(c, **overrides)


def company_client(make_client, **overrides):
    c = make_client()
    return c, signup_company(c, **overrides)


def post_job(company, **overrides):
    body = {"title": f"Job {uid()}", "category": "internship", "location": "San Jose", "salary": 50000}
    body.update(overrides)
    r = company.post("/companies/me/jobs", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def post_event(company, **overrides):
    body = {"name": f"Event {uid()}", "date": future(10)}
    body.update(overrides)
    r = company.post("/companies/me/events", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def apply_to(student, job_id, content=PDF):
    return student.post(f"/jobs/{job_id}/apply", files={"resume": ("resume.pdf", content, "application/pdf")})
