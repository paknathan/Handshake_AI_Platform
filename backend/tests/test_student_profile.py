import pytest
from helpers import JPEG, PNG, signup_student, student_client, uid, company_client


def _upload(client, data, name="p.png", ctype="image/png"):
    return client.post("/students/me/profile-picture", files={"picture": (name, data, ctype)})


# ---------- profile ----------

def test_get_profile_has_every_field_and_no_password(make_client):
    c, s = student_client(make_client)
    p = c.get("/students/me/profile").json()
    assert p["id"] == s["id"]
    for field in ["name", "email", "college_name", "date_of_birth", "city", "state", "country", "career_objective",
                  "degree", "major", "graduation_year", "cgpa", "experience", "skills", "profile_picture", "phone"]:
        assert field in p
    assert "hashed_password" not in p


def test_update_is_partial_and_persists(make_client):
    c, _ = student_client(make_client)
    r = c.put("/students/me/profile", json={"city": "San Jose", "skills": "Python, SQL", "cgpa": 3.7, "graduation_year": 2027})
    assert r.status_code == 200
    p = c.get("/students/me/profile").json()
    assert (p["city"], p["skills"], p["cgpa"], p["graduation_year"]) == ("San Jose", "Python, SQL", 3.7, 2027)
    assert p["college_name"] == "Test U"  # untouched


def test_optional_fields_can_be_cleared_with_null(make_client):
    c, _ = student_client(make_client)
    c.put("/students/me/profile", json={"city": "Palo Alto"})
    assert c.put("/students/me/profile", json={"city": None}).json()["city"] is None


@pytest.mark.parametrize("field", ["name", "email"])
def test_required_fields_cannot_be_nulled(make_client, field):
    c, _ = student_client(make_client)
    r = c.put("/students/me/profile", json={field: None})
    assert r.status_code == 400 and r.json()["detail"] == f"{field} cannot be empty"


def test_changing_email_to_one_in_use_is_400(make_client):
    c, _ = student_client(make_client)
    other = signup_student(make_client())
    r = c.put("/students/me/profile", json={"email": other["email"]})
    assert r.status_code == 400 and r.json()["detail"] == "Email already registered"
    assert c.put("/students/me/profile", json={"email": f"new.{uid()}@example.com"}).status_code == 200


@pytest.mark.parametrize("bad", [
    {"cgpa": 4.5}, {"cgpa": -1}, {"graduation_year": 1949}, {"graduation_year": 2101}, {"name": ""}, {"name": "x" * 121},
    {"email": "bad"}, {"phone": "9" * 21}, {"city": "c" * 81}, {"college_name": "c" * 151}, {"date_of_birth": "nope"},
])
def test_profile_update_rejects_bad_values(make_client, bad):
    c, _ = student_client(make_client)
    assert c.put("/students/me/profile", json=bad).status_code == 422


# ---------- profile picture ----------

def test_picture_upload_stores_serves_and_replaces(make_client, anon):
    c, _ = student_client(make_client)
    r = _upload(c, PNG)
    assert r.status_code == 200
    first = r.json()["profile_picture"]
    assert first.startswith("uploads/profile_pictures/") and first.endswith(".png")
    assert anon.get("/" + first).status_code == 200            # served publicly

    second = _upload(c, JPEG, "p.jpg", "image/jpeg").json()["profile_picture"]
    assert second.endswith(".jpg") and second != first
    assert anon.get("/" + first).status_code == 404            # old file removed
    assert anon.get("/" + second).status_code == 200


def test_picture_is_checked_by_content_not_by_declared_type(make_client):
    c, _ = student_client(make_client)
    assert _upload(c, b"this is not an image").status_code == 400
    assert _upload(c, b"%PDF-1.4 fake", "x.png", "image/png").status_code == 400


def test_picture_over_2mb_is_413_and_leaves_the_old_one(make_client):
    c, _ = student_client(make_client)
    good = _upload(c, PNG).json()["profile_picture"]
    assert _upload(c, PNG[:8] + b"C" * (2 * 1024 * 1024)).status_code == 413
    assert c.get("/students/me/profile").json()["profile_picture"] == good


def test_picture_endpoint_is_students_only(make_client):
    co, _ = company_client(make_client)
    assert _upload(co, PNG).status_code == 401


def test_resumes_folder_is_never_served_statically(anon):
    assert anon.get("/uploads/resumes/anything.pdf").status_code == 404
    assert anon.get("/uploads/resumes/").status_code == 404
