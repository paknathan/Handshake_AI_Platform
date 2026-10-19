import os

import pytest
from helpers import PDF, apply_to, company_client, post_job, student_client, uid



@pytest.fixture
def world(make_client):
    """Company A with one job and one real applicant (with an uploaded PDF); company B as an outsider."""
    a, a_user = company_client(make_client)
    b, _ = company_client(make_client)
    job = post_job(a)
    st, st_user = student_client(make_client, name=f"Applicant {uid()}")
    app_id = apply_to(st, job["id"]).json()["id"]
    return {"a": a, "b": b, "job": job, "st": st, "st_user": st_user, "app_id": app_id, "make_client": make_client}


def _insert_application(db_session, student_id, job_id, resume_path):
    from models import Application
    row = Application(student_id=student_id, job_id=job_id, resume_path=resume_path)
    db_session.add(row)
    db_session.commit()
    return row.id


# ---------- listing + filtering ----------

def test_applicants_are_listed_with_student_summary_only(world):
    rows = world["a"].get(f"/companies/me/jobs/{world['job']['id']}/applications").json()
    assert len(rows) == 1 and rows[0]["status"] == "Pending" and rows[0]["resume_available"] is True
    assert rows[0]["student"]["name"] == world["st_user"]["name"]
    assert not ({"email", "phone", "date_of_birth", "hashed_password"} & set(rows[0]["student"]))


def test_filter_by_status_and_unknown_status_is_422(world):
    url = f"/companies/me/jobs/{world['job']['id']}/applications"
    assert len(world["a"].get(url, params={"status": "Pending"}).json()) == 1
    assert world["a"].get(url, params={"status": "Declined"}).json() == []
    assert world["a"].get(url, params={"status": "Hired"}).status_code == 422


def test_other_companies_and_unknown_jobs_are_404(world):
    assert world["b"].get(f"/companies/me/jobs/{world['job']['id']}/applications").status_code == 404
    assert world["a"].get("/companies/me/jobs/99999999/applications").status_code == 404


def test_students_cannot_use_company_applicant_routes(world):
    st = world["st"]
    assert st.get(f"/companies/me/jobs/{world['job']['id']}/applications").status_code == 401
    assert st.put(f"/companies/me/applications/{world['app_id']}/status", json={"status": "Declined"}).status_code == 401
    assert st.get(f"/companies/me/applications/{world['app_id']}/resume").status_code == 401


# ---------- status updates ----------

def test_company_can_set_each_status_and_the_student_sees_it(world):
    for status in ["Reviewed", "Declined", "Pending"]:
        r = world["a"].put(f"/companies/me/applications/{world['app_id']}/status", json={"status": status})
        assert r.status_code == 200 and r.json()["status"] == status
        assert [a["status"] for a in world["st"].get("/students/me/applications").json()] == [status]


@pytest.mark.parametrize("body", [{"status": "Hired"}, {"status": ""}, {}, {"status": None}])
def test_invalid_status_is_422(world, body):
    assert world["a"].put(f"/companies/me/applications/{world['app_id']}/status", json=body).status_code == 422


def test_another_company_cannot_change_a_status(world):
    r = world["b"].put(f"/companies/me/applications/{world['app_id']}/status", json={"status": "Declined"})
    assert r.status_code == 404
    assert world["a"].get(f"/companies/me/jobs/{world['job']['id']}/applications").json()[0]["status"] == "Pending"
    assert world["a"].put("/companies/me/applications/99999999/status", json={"status": "Reviewed"}).status_code == 404


# ---------- resume preview ----------

def test_resume_is_streamed_inline_as_the_exact_uploaded_pdf(world):
    r = world["a"].get(f"/companies/me/applications/{world['app_id']}/resume")
    assert r.status_code == 200 and r.content == PDF
    assert r.headers["content-type"].startswith("application/pdf")
    assert r.headers["content-disposition"] == "inline" and r.headers["x-content-type-options"] == "nosniff"


def test_only_the_owning_company_can_preview(world):
    url = f"/companies/me/applications/{world['app_id']}/resume"
    assert world["b"].get(url).status_code == 404
    assert world["a"].get("/companies/me/applications/99999999/resume").status_code == 404


def test_missing_resume_file_is_a_404_and_flagged_unavailable(world, db_session):
    app_id = _insert_application(db_session, world["st_user"]["id"], world["job"]["id"], "resumes/seed_resume_7.pdf")
    r = world["a"].get(f"/companies/me/applications/{app_id}/resume")
    assert r.status_code == 404 and "not found" in r.json()["detail"].lower()
    rows = {x["application_id"]: x for x in world["a"].get(f"/companies/me/jobs/{world['job']['id']}/applications").json()}
    assert rows[app_id]["resume_available"] is False and rows[world["app_id"]]["resume_available"] is True


@pytest.mark.parametrize("stored", ["../../.env", "uploads/resumes/../../../../../etc/passwd", "/etc/passwd", "", "..", "uploads/resumes/"])
def test_a_stored_path_can_never_escape_the_resumes_folder(world, db_session, stored):
    app_id = _insert_application(db_session, world["st_user"]["id"], world["job"]["id"], stored)
    assert world["a"].get(f"/companies/me/applications/{app_id}/resume").status_code == 404


def test_symlinks_out_of_the_folder_are_not_followed(world, db_session):
    from config import settings
    settings.resume_dir.mkdir(parents=True, exist_ok=True)
    link = settings.resume_dir / f"zz_evil_{uid()}.pdf"
    os.symlink("/etc/hosts", link)
    try:
        app_id = _insert_application(db_session, world["st_user"]["id"], world["job"]["id"], f"uploads/resumes/{link.name}")
        assert world["a"].get(f"/companies/me/applications/{app_id}/resume").status_code == 404
    finally:
        link.unlink(missing_ok=True)


# ---------- viewing a student: contact details are conditional ----------

def test_applicants_contact_details_are_visible(world):
    world["st"].put("/students/me/profile", json={"phone": "5551234567"})
    d = world["a"].get(f"/companies/me/students/{world['st_user']['id']}").json()
    assert d["contact_visible"] is True and d["email"] == world["st_user"]["email"] and d["phone"] == "5551234567"


def test_unrelated_students_contact_details_are_hidden(world):
    other_client, other = student_client(world["make_client"])
    other_client.put("/students/me/profile", json={"phone": "5559990000", "major": "Data Science"})
    d = world["a"].get(f"/companies/me/students/{other['id']}").json()
    assert d["contact_visible"] is False and d["email"] is None and d["phone"] is None
    assert d["name"] == other["name"] and d["major"] == "Data Science"
    assert not ({"date_of_birth", "cgpa", "hashed_password"} & set(d))


def test_event_registrants_become_visible_too(world):
    from helpers import post_event
    st2, s2 = student_client(world["make_client"])
    ev = post_event(world["a"])
    assert world["a"].get(f"/companies/me/students/{s2['id']}").json()["contact_visible"] is False
    assert st2.post(f"/events/{ev['id']}/register").status_code == 201
    d = world["a"].get(f"/companies/me/students/{s2['id']}").json()
    assert d["contact_visible"] is True and d["email"] == s2["email"]


def test_visibility_is_per_company(world):
    d = world["b"].get(f"/companies/me/students/{world['st_user']['id']}").json()   # applied to A, not B
    assert d["contact_visible"] is False and d["email"] is None


def test_unknown_student_is_404(world):
    assert world["a"].get("/companies/me/students/99999999").status_code == 404
