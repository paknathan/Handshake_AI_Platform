import pytest
from helpers import JPEG, PNG, company_client, future, past, post_job, signup_company, student_client, uid


def _logo(client, data, name="l.png", ctype="image/png"):
    return client.post("/companies/me/profile-picture", files={"picture": (name, data, ctype)})


# ---------- profile ----------

def test_profile_get_and_partial_update(make_client):
    c, co = company_client(make_client, name="Acme")
    p = c.get("/companies/me/profile").json()
    assert p["id"] == co["id"] and p["name"] == "Acme" and "hashed_password" not in p
    r = c.put("/companies/me/profile", json={"description": "We build data tools", "contact_info": "hr@acme.test", "location": "Palo Alto"})
    assert r.status_code == 200
    p = c.get("/companies/me/profile").json()
    assert (p["description"], p["contact_info"], p["location"], p["name"]) == ("We build data tools", "hr@acme.test", "Palo Alto", "Acme")


@pytest.mark.parametrize("field", ["name", "email"])
def test_profile_required_fields_cannot_be_nulled(make_client, field):
    c, _ = company_client(make_client)
    r = c.put("/companies/me/profile", json={field: None})
    assert r.status_code == 400 and r.json()["detail"] == f"{field} cannot be empty"


def test_profile_email_must_be_unique(make_client):
    c, _ = company_client(make_client)
    other = signup_company(make_client())
    r = c.put("/companies/me/profile", json={"email": other["email"]})
    assert r.status_code == 400 and r.json()["detail"] == "Email already registered"


@pytest.mark.parametrize("bad", [{"name": ""}, {"name": "x" * 151}, {"email": "bad"}, {"location": "l" * 121}, {"contact_info": "c" * 256}])
def test_profile_rejects_bad_values_and_changes_nothing(make_client, bad):
    c, _ = company_client(make_client, name="Keep Me")
    assert c.put("/companies/me/profile", json=bad).status_code == 422
    assert c.get("/companies/me/profile").json()["name"] == "Keep Me"


def test_logo_upload_replace_reject_and_cleanup(make_client, anon):
    c, _ = company_client(make_client)
    first = _logo(c, PNG).json()["profile_picture"]
    assert first.startswith("uploads/profile_pictures/company_") and anon.get("/" + first).status_code == 200
    second = _logo(c, JPEG, "l.jpg", "image/jpeg").json()["profile_picture"]
    assert anon.get("/" + first).status_code == 404 and anon.get("/" + second).status_code == 200
    assert _logo(c, b"not an image").status_code == 400
    assert _logo(c, PNG[:8] + b"C" * (2 * 1024 * 1024)).status_code == 413
    assert c.get("/companies/me/profile").json()["profile_picture"] == second


def test_logo_endpoint_is_companies_only(make_client):
    st, _ = student_client(make_client)
    assert _logo(st, PNG).status_code == 401


# ---------- jobs ----------

def test_create_job_defaults_and_trimming(make_client):
    c, _ = company_client(make_client)
    r = c.post("/companies/me/jobs", json={"title": "  Data Analyst  ", "category": "internship"})
    j = r.json()
    assert r.status_code == 201 and j["title"] == "Data Analyst" and j["applicant_count"] == 0
    assert j["posting_date"] == __import__("datetime").date.today().isoformat() and j["deadline"] is None and j["salary"] is None


def test_create_job_with_every_field(make_client):
    c, _ = company_client(make_client)
    j = c.post("/companies/me/jobs", json={"title": "Eng", "category": "full_time", "posting_date": past(2), "deadline": future(9),
                                           "location": "San Jose", "salary": 45000.5, "description": "Build"}).json()
    assert (j["posting_date"], j["deadline"], j["location"], j["salary"], j["description"]) == (past(2), future(9), "San Jose", "45000.50", "Build")


@pytest.mark.parametrize("bad", [
    {"title": ""}, {"title": "   "}, {"title": "x" * 151}, {"category": "freelance"}, {"salary": -1}, {"salary": 100000000},
    {"salary": 12.345}, {"location": "l" * 121}, {"deadline": past(5)},
    {"posting_date": future(10), "deadline": future(1)}, {"deadline": "not-a-date"},
])
def test_create_job_rejects_bad_input(make_client, bad):
    c, _ = company_client(make_client)
    assert c.post("/companies/me/jobs", json={"title": "ok", "category": "full_time", **bad}).status_code == 422


def test_create_job_needs_title_and_category(make_client):
    c, _ = company_client(make_client)
    assert c.post("/companies/me/jobs", json={"category": "full_time"}).status_code == 422
    assert c.post("/companies/me/jobs", json={"title": "x"}).status_code == 422


def test_deadline_equal_to_posting_date_is_allowed(make_client):
    c, _ = company_client(make_client)
    assert c.post("/companies/me/jobs", json={"title": "x", "category": "full_time", "posting_date": future(3), "deadline": future(3)}).status_code == 201


def test_company_lists_only_its_own_jobs_newest_first(make_client):
    a, _ = company_client(make_client)
    b, _ = company_client(make_client)
    older = post_job(a, posting_date=past(10))
    newer = post_job(a, posting_date=past(1))
    post_job(b)
    assert [j["id"] for j in a.get("/companies/me/jobs").json()] == [newer["id"], older["id"]]
    assert len(b.get("/companies/me/jobs").json()) == 1


def test_new_jobs_are_visible_to_students_and_counts_follow_applications(make_client):
    from helpers import apply_to
    co, _ = company_client(make_client)
    job = post_job(co, title=f"Visible{uid()}")
    st, _ = student_client(make_client)
    assert [j["id"] for j in st.get("/jobs", params={"q": job["title"]}).json()] == [job["id"]]
    assert apply_to(st, job["id"]).status_code == 202
    assert {j["id"]: j["applicant_count"] for j in co.get("/companies/me/jobs").json()}[job["id"]] == 1
