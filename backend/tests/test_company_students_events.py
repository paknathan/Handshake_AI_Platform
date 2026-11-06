import datetime
import pytest
from helpers import company_client, future, past, post_event, signup_student, student_client, uid


# ---------- students tab ----------

@pytest.fixture
def pool(make_client):
    m = uid()
    co, _ = company_client(make_client)
    made = []
    for i, (major, skills) in enumerate([("Computer Science", "Python, SQL"), ("Data Science", "Python, Excel"), ("Mechanical Engineering", "CAD")]):
        c, s = student_client(make_client, name=f"{m} Pupil{i}", college_name=f"{m} Univ{i % 2}")
        c.put("/students/me/profile", json={"major": major, "skills": skills, "phone": "5550001111"})
        made.append(s)
    return {"m": m, "co": co, "made": made}


def _ids(resp):
    assert resp.status_code == 200, resp.text
    return {s["id"] for s in resp.json()}


def test_search_by_name_college_major_and_skill(pool):
    co, m, made = pool["co"], pool["m"], pool["made"]
    ids = [s["id"] for s in made]
    assert _ids(co.get("/companies/me/students", params={"q": f"{m} Pupil1"})) == {ids[1]}
    assert _ids(co.get("/companies/me/students", params={"q": f"{m} Univ0"})) == {ids[0], ids[2]}
    assert _ids(co.get("/companies/me/students", params={"q": m, "major": "data"})) == {ids[1]}
    assert _ids(co.get("/companies/me/students", params={"q": m, "skill": "python"})) == {ids[0], ids[1]}
    assert _ids(co.get("/companies/me/students", params={"q": m, "skill": "cad"})) == {ids[2]}


def test_filters_combine_with_and(pool):
    co, m, ids = pool["co"], pool["m"], [s["id"] for s in pool["made"]]
    assert _ids(co.get("/companies/me/students", params={"q": m, "major": "Computer", "skill": "SQL"})) == {ids[0]}
    assert _ids(co.get("/companies/me/students", params={"q": m, "major": "Data", "skill": "SQL"})) == set()


def test_results_include_skills_but_never_private_fields(pool):
    row = pool["co"].get("/companies/me/students", params={"q": f"{pool['m']} Pupil0"}).json()[0]
    assert row["skills"] == "Python, SQL"
    assert not ({"email", "phone", "date_of_birth", "cgpa", "hashed_password"} & set(row))


def test_wildcards_are_literal_and_long_queries_rejected(pool, make_client):
    signup_student(make_client(), name=f"{pool['m']} 100% Real", college_name="Under_Score U")
    for ch in ("%", "_"):
        rows = pool["co"].get("/companies/me/students", params={"q": ch}).json()
        assert rows and all(ch in (r["name"] + (r["college_name"] or "")) for r in rows)
    for field in ("q", "major", "skill"):
        assert pool["co"].get("/companies/me/students", params={field: "x" * 101}).status_code == 422


def test_students_search_is_companies_only(pool, make_client):
    st, _ = student_client(make_client)
    assert st.get("/companies/me/students").status_code == 401


# ---------- events ----------

def test_create_event_defaults_and_trimming(make_client):
    c, _ = company_client(make_client)
    r = c.post("/companies/me/events", json={"name": "  Info Session  ", "date": future(10), "time": "14:30:00", "location": "Palo Alto", "description": "Come by"})
    e = r.json()
    assert r.status_code == 201 and e["name"] == "Info Session" and e["eligibility"] == "All majors" and e["registration_count"] == 0
    assert e["time"] == "14:30:00" and e["location"] == "Palo Alto"


def test_specific_eligibility_is_kept_and_time_is_optional(make_client):
    c, _ = company_client(make_client)
    e = c.post("/companies/me/events", json={"name": "DS Night", "date": future(5), "eligibility": "Data Science"}).json()
    assert e["eligibility"] == "Data Science" and e["time"] is None


@pytest.mark.parametrize("bad", [
    {"date": past(1)}, {"name": ""}, {"name": "   "}, {"name": "x" * 151}, {"eligibility": "m" * 256}, {"location": "l" * 121},
    {"date": "not-a-date"}, {"time": "25:99"},
])
def test_create_event_rejects_bad_input(make_client, bad):
    c, _ = company_client(make_client)
    assert c.post("/companies/me/events", json={"name": "ok", "date": future(5), **bad}).status_code == 422


def test_name_and_date_are_required_and_today_is_allowed(make_client):
    c, _ = company_client(make_client)
    assert c.post("/companies/me/events", json={"date": future(5)}).status_code == 422
    assert c.post("/companies/me/events", json={"name": "x"}).status_code == 422
    assert c.post("/companies/me/events", json={"name": "today", "date": datetime.date.today().isoformat()}).status_code == 201


def test_events_are_listed_by_date_with_registration_counts(make_client):
    co, _ = company_client(make_client)
    later = post_event(co, date=future(20))
    sooner = post_event(co, date=future(2))
    s1, _ = student_client(make_client)
    s2, _ = student_client(make_client)
    for s in (s1, s2):
        assert s.post(f"/events/{sooner['id']}/register").status_code == 202
    rows = co.get("/companies/me/events").json()
    assert [r["id"] for r in rows] == [sooner["id"], later["id"]]
    assert [r["registration_count"] for r in rows] == [2, 0]


def test_registrations_list_the_students_without_contact_details(make_client):
    co, _ = company_client(make_client)
    ev = post_event(co)
    st, s = student_client(make_client)
    st.post(f"/events/{ev['id']}/register")
    rows = co.get(f"/companies/me/events/{ev['id']}/registrations").json()
    assert len(rows) == 1 and rows[0]["student"]["name"] == s["name"] and rows[0]["registration_id"]
    assert not ({"email", "phone"} & set(rows[0]["student"]))


def test_events_belong_to_one_company(make_client):
    a, _ = company_client(make_client)
    b, _ = company_client(make_client)
    ev = post_event(a)
    assert b.get("/companies/me/events").json() == []
    assert b.get(f"/companies/me/events/{ev['id']}/registrations").status_code == 404
    assert a.get("/companies/me/events/99999999/registrations").status_code == 404


def test_company_events_are_companies_only(make_client):
    st, _ = student_client(make_client)
    assert st.get("/companies/me/events").status_code == 401
    assert st.post("/companies/me/events", json={"name": "x", "date": future(3)}).status_code == 401
