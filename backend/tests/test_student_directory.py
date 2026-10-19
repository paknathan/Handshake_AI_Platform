from helpers import company_client, signup_student, student_client, uid


def _students(make_client, marker, n=3):
    """n students whose names/colleges/majors carry a unique marker."""
    viewer, _ = student_client(make_client)
    made = []
    for i in range(n):
        c, s = student_client(make_client, name=f"{marker} Person{i}", college_name=f"{marker} College{i % 2}")
        c.put("/students/me/profile", json={"major": "Computer Science" if i == 0 else "Data Science", "phone": "5551230000"})
        made.append(s)
    return viewer, made


def test_search_by_name_college_and_major(make_client):
    m = uid()
    viewer, made = _students(make_client, m)
    by_name = viewer.get("/students", params={"q": f"{m} Person1"}).json()
    assert [s["id"] for s in by_name] == [made[1]["id"]]
    by_college = viewer.get("/students", params={"q": f"{m} College0"}).json()
    assert {s["id"] for s in by_college} == {made[0]["id"], made[2]["id"]}
    by_major = viewer.get("/students", params={"q": m, "major": "computer"}).json()
    assert [s["id"] for s in by_major] == [made[0]["id"]]
    assert len(viewer.get("/students", params={"q": m}).json()) == 3


def test_results_are_sorted_by_name(make_client):
    m = uid()
    viewer, _ = _students(make_client, m)
    names = [s["name"] for s in viewer.get("/students", params={"q": m}).json()]
    assert names == sorted(names)


def test_search_text_is_literal_not_a_wildcard(make_client):
    m = uid()
    viewer, _ = _students(make_client, m)
    signup_student(make_client(), name=f"{m} 100% Match")
    signup_student(make_client(), name=f"{m} Under_Score")
    pct = viewer.get("/students", params={"q": "%"}).json()
    assert pct and all("%" in (s["name"] + (s["college_name"] or "")) for s in pct)
    under = viewer.get("/students", params={"q": "_"}).json()
    assert under and all("_" in (s["name"] + (s["college_name"] or "")) for s in under)


def test_directory_never_exposes_private_fields(make_client):
    m = uid()
    viewer, made = _students(make_client, m, n=1)
    row = viewer.get("/students", params={"q": m}).json()[0]
    assert not ({"email", "phone", "date_of_birth", "cgpa", "hashed_password"} & set(row))
    pub = viewer.get(f"/students/{made[0]['id']}")
    assert pub.status_code == 200
    assert not ({"email", "phone", "date_of_birth", "cgpa", "hashed_password"} & set(pub.json()))
    assert {"name", "college_name", "major", "degree", "career_objective", "skills"} <= set(pub.json())


def test_unknown_student_is_404_and_long_query_is_422(make_client):
    viewer, _ = student_client(make_client)
    assert viewer.get("/students/99999999").status_code == 404
    assert viewer.get("/students/-1").status_code == 404
    assert viewer.get("/students", params={"q": "x" * 101}).status_code == 422
    assert viewer.get("/students", params={"major": "x" * 101}).status_code == 422


def test_directory_is_students_only(make_client):
    co, _ = company_client(make_client)
    assert co.get("/students").status_code == 401
