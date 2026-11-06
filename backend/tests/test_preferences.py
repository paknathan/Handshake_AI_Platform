import pytest
from helpers import company_client, student_client

URL = "/students/me/preferences"
EMPTY = {"has_preferences": False, "job_categories": [], "job_cities": [], "job_keywords": [], "min_salary": None,
         "remote_ok": None, "event_cities": [], "event_keywords": [], "updated_at": None}


def test_nothing_saved_is_reported_plainly(make_client):
    c, _ = student_client(make_client)
    r = c.get(URL)
    assert r.status_code == 200 and r.json() == EMPTY


def test_save_cleans_input_and_get_returns_the_same(make_client):
    c, _ = student_client(make_client)
    r = c.put(URL, json={
        "job_categories": ["internship", "internship", "part_time"],
        "job_cities": ["  San Jose ", "san jose", "Santa Clara", "", "   ", "Washington, D.C."],
        "job_keywords": ["Data Science", "data science "], "min_salary": 45000.5, "remote_ok": True,
        "event_cities": ["Palo Alto"], "event_keywords": ["career fair"]})
    d = r.json()
    assert r.status_code == 200 and d["has_preferences"] is True
    assert d["job_categories"] == ["internship", "part_time"]
    assert d["job_cities"] == ["San Jose", "Santa Clara", "Washington, D.C."]   # trimmed, de-duplicated, comma kept
    assert d["job_keywords"] == ["Data Science"] and d["min_salary"] == "45000.50" and d["remote_ok"] is True
    assert d["updated_at"] is not None and c.get(URL).json() == d


def test_put_replaces_everything_and_keeps_one_row(make_client, db_session):
    c, s = student_client(make_client)
    c.put(URL, json={"job_categories": ["internship"], "min_salary": 1, "remote_ok": True, "event_cities": ["X"]})
    d = c.put(URL, json={"job_cities": ["Palo Alto"]}).json()
    assert d["job_categories"] == [] and d["min_salary"] is None and d["remote_ok"] is None and d["event_cities"] == []
    assert db_session.student_preferences.count_documents({"student_id": s["id"]}) == 1


def test_empty_save_counts_as_nothing_saved_but_zero_and_false_do_count(make_client):
    c, _ = student_client(make_client)
    assert c.put(URL, json={}).json()["has_preferences"] is False
    assert c.put(URL, json={"job_cities": None, "min_salary": None, "remote_ok": None}).status_code == 200
    assert c.put(URL, json={"min_salary": 0}).json()["has_preferences"] is True
    assert c.put(URL, json={"remote_ok": False}).json()["has_preferences"] is True


@pytest.mark.parametrize("bad", [
    {"job_categories": ["freelance"]}, {"min_salary": -1}, {"min_salary": 100000000}, {"min_salary": 12.345}, {"min_salary": "lots"},
    {"remote_ok": "yes"}, {"remote_ok": 1}, {"job_cities": "San Jose"}, {"job_keywords": [123]},
    {"job_cities": [f"City{i}" for i in range(11)]}, {"event_keywords": ["x" * 81]},
])
def test_bad_values_are_422_and_change_nothing(make_client, bad):
    c, _ = student_client(make_client)
    c.put(URL, json={"job_cities": ["San Jose"]})
    before = c.get(URL).json()
    assert c.put(URL, json=bad).status_code == 422
    assert c.get(URL).json() == before


def test_limits_are_inclusive(make_client):
    c, _ = student_client(make_client)
    assert c.put(URL, json={"job_cities": [f"City{i}" for i in range(10)]}).status_code == 200
    assert c.put(URL, json={"job_keywords": ["x" * 80]}).status_code == 200
    assert c.put(URL, json={"job_keywords": [f"k{i}" for i in range(9)] + ["K0", "k1 ", "K2"]}).status_code == 200  # dedupes to 9


def test_preferences_are_per_student_and_the_body_cannot_pick_the_owner(make_client):
    a, sa = student_client(make_client)
    b, sb = student_client(make_client)
    a.put(URL, json={"job_cities": ["OnlyA"], "min_salary": 99000})
    assert b.get(URL).json()["has_preferences"] is False
    assert b.put(URL, json={"student_id": sa["id"], "job_cities": ["OnlyB"]}).status_code == 200
    assert a.get(URL).json()["job_cities"] == ["OnlyA"] and b.get(URL).json()["job_cities"] == ["OnlyB"]
    assert b.delete(URL).status_code == 204 and a.get(URL).json()["job_cities"] == ["OnlyA"]


def test_delete_clears_and_is_idempotent(make_client):
    c, _ = student_client(make_client)
    c.put(URL, json={"job_cities": ["X"]})
    r = c.delete(URL)
    assert r.status_code == 204 and r.content == b""
    assert c.get(URL).json() == EMPTY and c.delete(URL).status_code == 204


def test_preferences_are_unique_per_student_even_when_saves_race(make_client, db_session):
    """The unique index on student_id (Lab 2's replacement for the MySQL UNIQUE constraint) backs the
    one-document-per-student rule even if two first saves arrive together."""
    import pymongo
    c, s = student_client(make_client)
    c.put(URL, json={"job_cities": ["X"]})
    with pytest.raises(pymongo.errors.DuplicateKeyError):
        db_session.student_preferences.insert_one({"_id": 10**9, "student_id": s["id"]})


def test_companies_cannot_use_student_preferences(make_client):
    co, _ = company_client(make_client)
    assert co.get(URL).status_code == 401 and co.put(URL, json={}).status_code == 401
