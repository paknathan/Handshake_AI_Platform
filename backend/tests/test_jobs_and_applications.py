import pytest
from helpers import apply_to, company_client, future, past, post_job, student_client, uid


@pytest.fixture
def world(make_client):
    """A company with a few jobs (all carrying a unique marker) and a student who can search them."""
    m = uid()
    co, co_user = company_client(make_client, name=f"Acme{m}", description="We build things", contact_info="hr@acme.test")
    jobs = {
        "old_intern": post_job(co, title=f"Analyst{m}", category="internship", location="San Jose", posting_date=past(20), deadline=future(30)),
        "new_ft": post_job(co, title=f"Engineer{m}", category="full_time", location="Palo Alto", posting_date=past(1), deadline=future(30)),
        "pt": post_job(co, title=f"Barista{m}", category="part_time", location="Santa Clara", salary=20000),
    }
    st, st_user = student_client(make_client)
    return {"m": m, "co": co, "co_user": co_user, "jobs": jobs, "st": st, "st_user": st_user}


# ---------- search ----------

def test_search_by_title_and_by_company_name(world):
    st, m = world["st"], world["m"]
    assert [j["title"] for j in st.get("/jobs", params={"q": f"Analyst{m}"}).json()] == [f"Analyst{m}"]
    assert len(st.get("/jobs", params={"q": f"Acme{m}"}).json()) == 3   # company name matches all three


def test_search_filters_by_category_and_city(world):
    st, m = world["st"], world["m"]
    q = {"q": f"Acme{m}"}
    assert [j["category"] for j in st.get("/jobs", params={**q, "category": "internship"}).json()] == ["internship"]
    assert [j["location"] for j in st.get("/jobs", params={**q, "city": "palo"}).json()] == ["Palo Alto"]
    assert st.get("/jobs", params={**q, "category": "full_time", "city": "San Jose"}).json() == []


def test_results_are_newest_posting_first_and_have_the_listed_fields(world):
    st, m = world["st"], world["m"]
    rows = st.get("/jobs", params={"q": f"Acme{m}"}).json()
    assert rows[-1]["title"] == f"Analyst{m}"                           # posted 20 days ago -> last
    assert set(rows[0]) == {"id", "title", "company_name", "location", "category", "salary", "deadline"}


def test_unknown_category_is_422(world):
    assert world["st"].get("/jobs", params={"category": "freelance"}).status_code == 422


def test_job_details_include_company_info(world):
    j = world["jobs"]["old_intern"]
    d = world["st"].get(f"/jobs/{j['id']}").json()
    assert d["company_name"] == f"Acme{world['m']}" and d["company_description"] == "We build things"
    assert d["company_contact_info"] == "hr@acme.test" and d["posting_date"] == past(20)
    assert world["st"].get("/jobs/99999999").status_code == 404


# ---------- applying ----------

def test_apply_creates_a_pending_application_with_a_stored_resume(world):
    job = world["jobs"]["new_ft"]
    r = apply_to(world["st"], job["id"])
    assert r.status_code == 202      # accepted: the application worker stores it
    a = r.json()
    assert a["status"] == "Pending" and a["job_title"] == job["title"] and a["resume_path"].startswith("uploads/resumes/")


def test_cannot_apply_twice(world):
    job = world["jobs"]["new_ft"]
    assert apply_to(world["st"], job["id"]).status_code == 202
    r = apply_to(world["st"], job["id"])
    assert r.status_code == 400 and r.json()["detail"] == "You already applied to this job"


def test_resume_must_be_a_pdf(world):
    job = world["jobs"]["new_ft"]
    r = world["st"].post(f"/jobs/{job['id']}/apply", files={"resume": ("r.txt", b"hello", "text/plain")})
    assert r.status_code == 400 and r.json()["detail"] == "Resume must be a PDF file"
    assert world["st"].post(f"/jobs/{job['id']}/apply").status_code == 422     # no file at all


def test_cannot_apply_after_the_deadline(make_client, world):
    closed = post_job(world["co"], posting_date=past(30), deadline=past(5))
    r = apply_to(world["st"], closed["id"])
    assert r.status_code == 400 and r.json()["detail"] == "Application deadline has passed"


def test_apply_to_unknown_job_is_404(world):
    assert apply_to(world["st"], 99999999).status_code == 404


def test_applications_are_listed_with_status_filter(make_client, world):
    st = world["st"]
    a = apply_to(st, world["jobs"]["new_ft"]["id"]).json()
    apply_to(st, world["jobs"]["pt"]["id"])
    rows = st.get("/students/me/applications").json()
    assert len(rows) == 2 and set(rows[0]) == {"id", "job_id", "job_title", "company_name", "status", "applied_date", "resume_path"}
    assert len(st.get("/students/me/applications", params={"status": "Pending"}).json()) == 2
    assert st.get("/students/me/applications", params={"status": "Declined"}).json() == []
    assert st.get("/students/me/applications", params={"status": "Hired"}).status_code == 422
    # a company decision shows up on the student's side
    r = world["co"].put(f"/companies/me/applications/{a['id']}/status", json={"status": "Reviewed"})
    assert r.status_code == 200
    assert [x["status"] for x in st.get("/students/me/applications", params={"status": "Reviewed"}).json()] == ["Reviewed"]


def test_students_only_see_their_own_applications(make_client, world):
    apply_to(world["st"], world["jobs"]["pt"]["id"])
    other, _ = student_client(make_client)
    assert other.get("/students/me/applications").json() == []


# ---------- rules added during the refactor ----------

def test_job_search_text_is_literal_not_a_wildcard(world, make_client):
    m = world["m"]
    post_job(world["co"], title=f"Bonus{m} 100% Remote", location="Santa Clara")
    st = world["st"]
    assert [j["title"] for j in st.get("/jobs", params={"q": "100% Remote"}).json()] == [f"Bonus{m} 100% Remote"]
    assert st.get("/jobs", params={"q": f"Bonus{m} 1_0"}).json() == []      # '_' is not "any one character"
    assert st.get("/jobs", params={"q": "%", "city": "Santa Clara"}).json() != st.get("/jobs", params={"city": "Santa Clara"}).json()


def test_resume_bytes_must_really_be_a_pdf(world):
    job = world["jobs"]["new_ft"]
    r = world["st"].post(f"/jobs/{job['id']}/apply", files={"resume": ("fake.pdf", b"just text, not a pdf", "application/pdf")})
    assert r.status_code == 400 and r.json()["detail"] == "Resume must be a PDF file"
    assert world["st"].get("/students/me/applications").json() == []         # nothing was saved


def test_resume_over_10mb_is_413_and_nothing_is_saved(world):
    job = world["jobs"]["new_ft"]
    big = b"%PDF-" + b"x" * (10 * 1024 * 1024)
    r = world["st"].post(f"/jobs/{job['id']}/apply", files={"resume": ("big.pdf", big, "application/pdf")})
    assert r.status_code == 413 and r.json()["detail"] == "Resume must be 10 MB or smaller"
    assert world["st"].get("/students/me/applications").json() == []
