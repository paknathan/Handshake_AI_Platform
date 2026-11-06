"""
The assistant reaches the platform through a Platform: DirectPlatform (in-process) or HttpPlatform (calls the other services
over HTTP as the student). These tests check that the two give identical answers, that the student's login is what the
other services see, and that failures turn into clear errors. The "HTTP" calls here go to the real app through
Starlette's in-process client, so the routes, parameters and authorization are exercised for real.
"""
import datetime

import httpx
import pytest
from fastapi.testclient import TestClient
from helpers import company_client, post_event, post_job, student_client, uid
from test_agent import FakeModel, call, say, use

from assistant import agent, platform, tools
from assistant.platform import DirectPlatform, HttpPlatform, use_platform, use_session
from core.config import settings
from core.exceptions import AuthenticationError, BadRequestError, NotFoundError, ServiceUnavailableError

BASE = "http://testserver"


def http_platform(app) -> HttpPlatform:
    """An HttpPlatform whose 'services' are the app itself, with no login of its own."""
    return HttpPlatform({"student": BASE, "job": BASE, "event": BASE}, client=TestClient(app))


@pytest.fixture
def world(make_client, app):
    tag = uid()
    co, _ = company_client(make_client)
    future = lambda d: (datetime.date.today() + datetime.timedelta(days=d)).isoformat()  # noqa: E731
    jobs = [
        post_job(co, title=f"Data {tag} analyst", category="internship", location="San Jose", salary=90000, deadline=future(20), description="Python and SQL"),
        post_job(co, title=f"Chef {tag}", category="part_time", location="Palo Alto", salary=30000, deadline=future(5), description="Cooking"),
        post_job(co, title=f"Remote {tag} writer", category="full_time", location="Remote", salary=60000, description="Writing, Excel"),
    ]
    events = [post_event(co, name=f"Meetup {tag}", location="San Jose", eligibility="All majors"),
              post_event(co, name=f"CS night {tag}", location="Santa Clara", eligibility="Computer Science", date=future(30))]
    student, user = student_client(make_client, major="Computer Science")
    student.put("/students/me/preferences", json={"job_categories": ["internship"], "job_cities": ["San Jose"], "min_salary": 50000.5})
    return {"tag": tag, "jobs": jobs, "events": events, "student": student, "user": user, "make_client": make_client, "app": app}


@pytest.fixture
def both(world):
    """(direct, http) platforms, with the student's login set for the HTTP one."""
    session = use_session(world["student"].cookies.get(settings.session_cookie_name))
    yield DirectPlatform(), http_platform(world["app"])
    platform.reset_session(session)


# ---------- the two give identical answers ----------

@pytest.mark.parametrize("filters", [
    {},
    {"category": "internship"},
    {"city": "palo alto"},
    {"company": "Company"},
    {"min_salary": 50000},
    {"skills": "sql, cooking"},
    {"remote": True},
    {"deadline_before": datetime.date.today() + datetime.timedelta(days=10)},
    {"open_only": True, "order": "deadline", "limit": 2},
    {"order": "newest"},
])
def test_job_search_gives_the_same_results_both_ways(world, both, filters):
    direct, http = both
    f = {"title": world["tag"], **filters} if "company" not in filters else {**filters}
    if "company" in filters:
        f["title"] = world["tag"]
    assert direct.search_jobs(**f) == http.search_jobs(**f)


def test_job_search_actually_filters(world, both):
    direct, http = both
    names = lambda r: sorted(j["title"] for j in r)  # noqa: E731
    assert names(http.search_jobs(title=world["tag"], category="part_time")) == [f"Chef {world['tag']}"]
    assert names(http.search_jobs(title=world["tag"], remote=True)) == [f"Remote {world['tag']} writer"]
    assert names(http.search_jobs(title=world["tag"], skills="excel")) == [f"Remote {world['tag']} writer"]
    by_deadline = [j["title"] for j in http.search_jobs(title=world["tag"], order="deadline", open_only=True)]
    # soonest deadline first; a job with no deadline sorts before any dated one (as on Lab 1's MySQL) and open_only keeps it
    assert by_deadline == [f"Remote {world['tag']} writer", f"Chef {world['tag']}", f"Data {world['tag']} analyst"]
    assert len(http.search_jobs(title=world["tag"], limit=1)) == 1


def test_job_details_match_and_a_missing_job_is_none(world, both):
    direct, http = both
    job_id = world["jobs"][0]["id"]
    assert direct.job_details(job_id) == http.job_details(job_id)
    assert http.job_details(job_id)["company_location"] and http.job_details(99999999) is None and direct.job_details(99999999) is None


@pytest.mark.parametrize("filters", [{}, {"city": "san jose"}, {"major": "Computer Science"}, {"major": "Biology"},
                                      {"date_from": datetime.date.today() + datetime.timedelta(days=20)},
                                      {"date_to": datetime.date.today() + datetime.timedelta(days=15)}, {"limit": 1}])
def test_event_search_gives_the_same_results_both_ways(world, both, filters):
    direct, http = both
    f = {"q": world["tag"], **filters}
    assert direct.search_events(**f) == http.search_events(**f)


def test_preferences_match(world, both):
    direct, http = both
    d, h = direct.preferences(world["user"]["id"]), http.preferences(world["user"]["id"])
    assert d == h and h["has_preferences"] is True and h["min_salary"] == "50000.50"


def test_saving_a_job_and_registering_look_the_same_both_ways(world, both):
    direct, http = both
    job, event = world["jobs"][0], world["events"][0]
    via_http = http.save_job(world["user"]["id"], job["id"])
    assert via_http == {"job_id": job["id"], "title": job["title"], "company_name": via_http["company_name"]}
    other, other_user = student_client(world["make_client"])
    assert direct.save_job(other_user["id"], job["id"]) == via_http
    registration = http.register_event(world["user"]["id"], event["id"])
    assert registration["event_name"] == event["name"] and registration["event_id"] == event["id"]
    assert set(direct.register_event(other_user["id"], event["id"])) == set(registration)


# ---------- the tools say the same thing either way ----------

def test_every_tool_gives_the_same_text_both_ways(world, both):
    direct, http = both
    sid, job_id = world["user"]["id"], world["jobs"][0]["id"]
    calls = [("search_jobs", dict(title=world["tag"])), ("search_jobs", dict(title=world["tag"], category="internship", min_salary=50000)),
             ("get_job_details", dict(job_id=job_id)), ("get_job_details", dict(job_id=99999999)),
             ("search_events", dict(name=world["tag"])), ("search_events", dict(name=world["tag"], major="Computer Science")),
             ("get_student_preferences", {})]
    try:
        for name, args in calls:
            use_platform(direct)
            expected = tools.TOOL_REGISTRY[name](sid, **args)
            use_platform(http)
            assert tools.TOOL_REGISTRY[name](sid, **args) == expected, name
            assert not expected.startswith(("Search could not", "Unable to", "Could not load")), (name, expected)
    finally:
        use_platform(None)


# ---------- the student's own login is what the other services see ----------

def test_without_a_login_the_other_services_refuse(world):
    http = http_platform(world["app"])          # no session token set for this request
    with pytest.raises(AuthenticationError):
        http.search_jobs(title=world["tag"])
    with pytest.raises(AuthenticationError):
        http.save_job(1, world["jobs"][0]["id"])


def test_a_company_login_cannot_use_the_assistant_platform(world):
    co, _ = company_client(world["make_client"])
    session = use_session(co.cookies.get(settings.session_cookie_name))
    try:
        with pytest.raises(AuthenticationError):
            http_platform(world["app"]).search_jobs()
    finally:
        platform.reset_session(session)


def test_the_chat_endpoint_forwards_the_students_login_to_the_services(world):
    """End to end: /assistant/chat -> agent -> tool -> HttpPlatform -> the job route, authenticated as the student."""
    job = world["jobs"][0]
    model = FakeModel(use(call("search_jobs", title=world["tag"], category="internship")), say("Found it."))
    previous = agent._client
    agent._client = model
    use_platform(http_platform(world["app"]))
    try:
        r = world["student"].post("/assistant/chat", json={"message": "find me a data internship"})
    finally:
        use_platform(None)
        agent._client = previous
    assert r.status_code == 200 and r.json()["reply"] == "Found it."
    tool_text = next(m["content"] for m in model.seen[1] if m["role"] == "tool")
    assert job["title"] in tool_text and f"ID: {job['id']}" in tool_text      # the service answered: the login was forwarded


# ---------- errors ----------

def test_service_errors_become_clear_domain_errors(world, both):
    _, http = both
    job_id = world["jobs"][0]["id"]
    http.save_job(world["user"]["id"], job_id)
    with pytest.raises(BadRequestError, match="already saved"):
        http.save_job(world["user"]["id"], job_id)
    with pytest.raises(NotFoundError, match="No job found"):
        http.save_job(world["user"]["id"], 99999999)
    with pytest.raises(BadRequestError, match="Not eligible"):
        other, other_user = student_client(world["make_client"], major="Biology")
        session = use_session(other.cookies.get(settings.session_cookie_name))
        try:
            http.register_event(other_user["id"], world["events"][1]["id"])
        finally:
            platform.reset_session(session)


def test_an_unreachable_or_failing_service_is_reported_not_crashed(world):
    def refuse(request):
        raise httpx.ConnectError("connection refused")

    down = HttpPlatform({"student": BASE, "job": BASE, "event": BASE}, client=httpx.Client(transport=httpx.MockTransport(refuse)))
    with pytest.raises(ServiceUnavailableError, match="job service did not answer"):
        down.search_jobs()
    broken = HttpPlatform({"student": BASE, "job": BASE, "event": BASE},
                          client=httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(500))))
    with pytest.raises(ServiceUnavailableError):
        broken.search_events()
    # and a tool turns that into a sentence the model can use, never an exception
    use_platform(down)
    try:
        assert "could not be completed" in tools.search_jobs(1, title="x")
    finally:
        use_platform(None)


def test_health_says_which_services_can_be_reached(world):
    assert DirectPlatform().health() == {"mode": "direct"}
    assert http_platform(world["app"]).health() == {"mode": "http", "student": "ok", "job": "ok", "event": "ok"}
    down = HttpPlatform({"student": BASE, "job": BASE}, client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503))))
    assert down.health() == {"mode": "http", "student": "HTTP 503", "job": "HTTP 503"}


def test_the_platform_is_chosen_from_the_settings():
    use_platform(None)
    try:
        assert isinstance(platform.get_platform(), DirectPlatform)
        use_platform(None)
        # Settings is a frozen dataclass; set the three URLs the way the container's environment would
        object.__setattr__(settings, "student_service_url", "http://s")
        object.__setattr__(settings, "job_service_url", "http://j")
        object.__setattr__(settings, "event_service_url", "http://e")
        assert isinstance(platform.get_platform(), HttpPlatform)
    finally:
        for name in ("student_service_url", "job_service_url", "event_service_url"):
            object.__setattr__(settings, name, "")
        use_platform(None)

