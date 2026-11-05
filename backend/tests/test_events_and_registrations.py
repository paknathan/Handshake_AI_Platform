import datetime
import pytest
from helpers import company_client, future, post_event, student_client, uid


@pytest.fixture
def world(make_client):
    m = uid()
    co, co_user = company_client(make_client, name=f"Host{m}")
    events = {
        "open": post_event(co, name=f"Open{m}", date=future(5), eligibility=None),
        "cs": post_event(co, name=f"CSOnly{m}", date=future(3), eligibility="Computer Science"),
        "later": post_event(co, name=f"Later{m}", date=future(40), time="09:30:00", location="Palo Alto", description="Come"),
    }
    st, st_user = student_client(make_client)
    st.put("/students/me/profile", json={"major": "Data Science"})
    return {"m": m, "co": co, "events": events, "st": st}


def test_events_are_upcoming_only_and_soonest_first(world, db_session):
    from core import db as store
    from models import Event
    m, st = world["m"], world["st"]
    company_id = store.get(db_session, Event, world["events"]["open"]["id"]).company_id
    store.insert(db_session, Event, company_id=company_id, name=f"Past{m}",
                 date=datetime.date.today() - datetime.timedelta(days=3), eligibility="All majors")
    rows = st.get("/events", params={"q": m}).json()
    names = [e["name"] for e in rows]
    assert names == [f"CSOnly{m}", f"Open{m}", f"Later{m}"]            # ascending by date, past one excluded
    assert set(rows[0]) == {"id", "name", "company_name", "date", "time", "location", "eligibility"}


def test_search_by_name_is_a_substring_match(world):
    m = world["m"]
    assert [e["name"] for e in world["st"].get("/events", params={"q": f"later{m}"}).json()] == [f"Later{m}"]
    assert world["st"].get("/events", params={"q": f"nothing-{m}"}).json() == []


def test_event_details_and_404(world):
    ev = world["events"]["later"]
    d = world["st"].get(f"/events/{ev['id']}").json()
    assert d["description"] == "Come" and d["time"] == "09:30:00" and d["location"] == "Palo Alto"
    assert world["st"].get("/events/99999999").status_code == 404


def test_blank_eligibility_means_all_majors(world):
    assert world["events"]["open"]["eligibility"] == "All majors"


def test_register_for_an_open_event_then_see_it_listed(world):
    st, ev = world["st"], world["events"]["open"]
    r = st.post(f"/events/{ev['id']}/register")
    assert r.status_code == 202 and r.json()["event_name"] == ev["name"]   # accepted: the event worker stores it
    regs = st.get("/students/me/registrations").json()
    assert [x["event_id"] for x in regs] == [ev["id"]] and set(regs[0]) == {"id", "event_id", "event_name", "date", "registered_at"}


def test_eligibility_must_match_the_students_major_exactly(world):
    st, ev = world["st"], world["events"]["cs"]
    r = st.post(f"/events/{ev['id']}/register")
    assert r.status_code == 400 and "requires major 'Computer Science'" in r.json()["detail"]
    st.put("/students/me/profile", json={"major": "Computer Science"})
    assert st.post(f"/events/{ev['id']}/register").status_code == 202


def test_cannot_register_twice(world):
    st, ev = world["st"], world["events"]["open"]
    assert st.post(f"/events/{ev['id']}/register").status_code == 202
    r = st.post(f"/events/{ev['id']}/register")
    assert r.status_code == 400 and r.json()["detail"] == "Already registered for this event"


def test_register_for_unknown_event_is_404(world):
    assert world["st"].post("/events/99999999/register").status_code == 404


def test_registrations_are_private_to_each_student(make_client, world):
    world["st"].post(f"/events/{world['events']['open']['id']}/register")
    other, _ = student_client(make_client)
    assert other.get("/students/me/registrations").json() == []
