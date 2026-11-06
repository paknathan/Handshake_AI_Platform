import pytest
from helpers import PASSWORD, signup_company, signup_student, uid


# ---------- signup / login / logout ----------

def test_student_signup_logs_in_and_never_returns_the_password(make_client):
    c = make_client()
    s = signup_student(c, name="Ada Lovelace")
    assert s["name"] == "Ada Lovelace"
    assert "hashed_password" not in s
    me = c.get("/auth/me").json()
    assert me["role"] == "student" and me["user"]["id"] == s["id"]


def test_student_password_is_stored_as_a_bcrypt_hash(make_client, db_session):
    from core import db as store
    from models import Student
    c = make_client()
    s = signup_student(c)
    row = store.get(db_session, Student, s["id"])
    assert row.hashed_password.startswith("$2") and row.hashed_password != PASSWORD


def test_company_signup_logs_in(make_client):
    c = make_client()
    co = signup_company(c, name="Acme")
    me = c.get("/auth/me").json()
    assert me["role"] == "company" and me["user"]["id"] == co["id"] and "hashed_password" not in co


def test_duplicate_email_is_rejected_for_both_roles(make_client):
    a, b = make_client(), make_client()
    s = signup_student(a)
    r = b.post("/auth/student/signup", json={"name": "Dup", "email": s["email"], "password": PASSWORD})
    assert r.status_code == 400 and r.json()["detail"] == "Email already registered"
    co = signup_company(a)
    r = b.post("/auth/company/signup", json={"name": "Dup", "email": co["email"], "password": PASSWORD})
    assert r.status_code == 400 and r.json()["detail"] == "Email already registered"


@pytest.mark.parametrize("kind,signup", [("student", signup_student), ("company", signup_company)])
def test_login_logout_cycle(make_client, kind, signup):
    c = make_client()
    user = signup(c)
    assert c.post("/auth/logout").status_code == 200
    assert c.get("/auth/me").status_code == 401
    ok = c.post(f"/auth/{kind}/login", json={"email": user["email"], "password": PASSWORD})
    assert ok.status_code == 200 and ok.json()["id"] == user["id"]
    assert c.get("/auth/me").json()["role"] == kind


@pytest.mark.parametrize("kind", ["student", "company"])
def test_login_failures_are_401_with_a_generic_message(make_client, kind):
    c = make_client()
    r = c.post(f"/auth/{kind}/login", json={"email": f"nobody.{uid()}@example.com", "password": "whatever123"})
    assert r.status_code == 401 and r.json()["detail"] == "Invalid email or password"
    user = (signup_student if kind == "student" else signup_company)(c)
    r = c.post(f"/auth/{kind}/login", json={"email": user["email"], "password": "wrong-password"})
    assert r.status_code == 401 and r.json()["detail"] == "Invalid email or password"


def test_a_student_cannot_log_in_through_the_company_endpoint(make_client):
    c = make_client()
    s = signup_student(c)
    r = make_client().post("/auth/company/login", json={"email": s["email"], "password": PASSWORD})
    assert r.status_code == 401


def test_me_requires_a_login(anon):
    r = anon.get("/auth/me")
    assert r.status_code == 401 and r.json()["detail"] == "Not logged in"


# ---------- input validation: every bad value is a clean 422, never a 500 ----------

LONG_EMAIL = "a" * 60 + "@" + "b" * 60 + ".com"
STUDENT_BAD = [
    {"name": "x" * 121}, {"name": ""}, {"name": "   "}, {"college_name": "c" * 151}, {"city": "c" * 81},
    {"state": "c" * 81}, {"country": "c" * 81}, {"degree": "d" * 101}, {"major": "m" * 101},
    {"graduation_year": 99999999999}, {"graduation_year": 1949}, {"graduation_year": 2101},
    {"password": "short12"}, {"password": "p" * 73}, {"password": "é" * 40},  # 80 bytes
    {"email": "not-an-email"}, {"email": LONG_EMAIL}, {"date_of_birth": "not-a-date"},
]


@pytest.mark.parametrize("bad", STUDENT_BAD, ids=lambda b: next(iter(b)) + "=" + str(next(iter(b.values())))[:12])
def test_student_signup_rejects_bad_input(anon, bad):
    body = {"name": "Probe", "email": f"s.{uid()}@example.com", "password": PASSWORD, **bad}
    assert anon.post("/auth/student/signup", json=body).status_code == 422


COMPANY_BAD = [
    {"name": "x" * 151}, {"name": ""}, {"name": "   "}, {"location": "l" * 121}, {"contact_info": "c" * 256},
    {"description": "d" * 5001}, {"password": "short12"}, {"password": "p" * 73}, {"email": "nope"}, {"email": LONG_EMAIL},
]


@pytest.mark.parametrize("bad", COMPANY_BAD, ids=lambda b: next(iter(b)) + "=" + str(next(iter(b.values())))[:12])
def test_company_signup_rejects_bad_input(anon, bad):
    body = {"name": "Probe Co", "email": f"c.{uid()}@example.com", "password": PASSWORD, **bad}
    assert anon.post("/auth/company/signup", json=body).status_code == 422


def test_boundary_values_are_accepted(make_client):
    c = make_client()
    signup_student(c, name="n" * 120, password="p" * 72, graduation_year=2100, city="c" * 80)
    signup_student(make_client(), name="Zoë 李 🙂")
    signup_company(make_client(), name="n" * 150, location="l" * 120, contact_info="c" * 255)


def test_signup_trims_names_and_stores_blank_optionals_as_null(make_client, db_session):
    from core import db as store
    from models import Student
    c = make_client()
    s = signup_student(c, name="  Trim Me  ", college_name="   ", major="")
    assert s["name"] == "Trim Me"
    row = store.get(db_session, Student, s["id"])
    assert row.college_name is None and row.major is None


def test_malformed_json_is_a_422(anon):
    r = anon.post("/auth/student/login", content="{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422


# ---------- authorization: right role, right resource ----------

def test_wrong_role_gets_a_clear_401(make_client):
    student, _ = (lambda c: (c, signup_student(c)))(make_client())
    company, _ = (lambda c: (c, signup_company(c)))(make_client())
    r = student.get("/companies/me/profile")
    assert r.status_code == 401 and r.json()["detail"] == "Not logged in as a company"
    r = company.get("/students/me/profile")
    assert r.status_code == 401 and r.json()["detail"] == "Not logged in as a student"


PROTECTED = [
    ("get", "/students/me/profile"), ("put", "/students/me/profile"), ("get", "/students/me/applications"),
    ("get", "/students/me/registrations"), ("get", "/students"), ("get", "/students/1"), ("get", "/jobs"),
    ("get", "/jobs/1"), ("post", "/jobs/1/apply"), ("get", "/events"), ("get", "/events/1"), ("post", "/events/1/register"),
    ("get", "/students/me/preferences"), ("put", "/students/me/preferences"), ("delete", "/students/me/preferences"),
    ("post", "/students/me/profile-picture"),
    ("get", "/companies/me/profile"), ("put", "/companies/me/profile"), ("get", "/companies/me/jobs"), ("post", "/companies/me/jobs"),
    ("get", "/companies/me/jobs/1/applications"), ("put", "/companies/me/applications/1/status"),
    ("get", "/companies/me/applications/1/resume"), ("get", "/companies/me/students"), ("get", "/companies/me/students/1"),
    ("get", "/companies/me/events"), ("post", "/companies/me/events"), ("get", "/companies/me/events/1/registrations"),
    ("post", "/companies/me/profile-picture"),
]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_every_protected_route_requires_a_login(anon, method, path):
    assert getattr(anon, method)(path).status_code == 401
