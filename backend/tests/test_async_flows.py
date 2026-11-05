"""
The asynchronous flows: what the API queues, what the workers write, and what happens when events repeat or
Kafka is down. Most tests swap in a bus that only RECORDS events (nothing is handled until the test delivers
them), which is how the real system behaves: the API replies first, the worker writes a moment later.
"""
import pytest
from helpers import PDF, apply_to, company_client, post_event, post_job, student_client, uid

from messaging import topics
from messaging import bus as bus_module
from messaging.bus import InlineBus, PublishError
from messaging.idempotency import idempotent
from workers.registry import WORKERS


class RecordingBus(InlineBus):
    """Records events but does not run any worker: the API has replied, the worker has not run yet."""

    def publish(self, topic, key, event):
        self.published.append((topic, key, event))


class DownBus(InlineBus):
    def publish(self, topic, key, event):
        raise PublishError("Kafka is down")


@pytest.fixture
def bus():
    previous = bus_module._bus
    recording = RecordingBus()
    bus_module.use_bus(recording)
    yield recording
    bus_module.use_bus(previous)


@pytest.fixture
def kafka_down():
    previous = bus_module._bus
    bus_module.use_bus(DownBus())
    yield
    bus_module.use_bus(previous)


def deliver(db, bus, topic, times=1):
    """What a worker does: hand each recorded event of `topic` to its handler (through the idempotency wrapper)."""
    for spec in WORKERS.values():
        if topic in spec.handlers:
            handler = idempotent(spec.name, spec.handlers[topic])
            for t, _key, event in list(bus.published):
                if t == topic:
                    for _ in range(times):
                        handler(db, event)


@pytest.fixture
def setup(make_client):
    company, _ = company_client(make_client)
    job = post_job(company)
    student, user = student_client(make_client)
    return {"co": company, "job": job, "st": student, "student": user, "make_client": make_client}


def resume_files(db):
    return db["resumes.files"].count_documents({})


# ---------- applying ----------

def test_applying_only_queues_the_application_until_the_worker_writes_it(setup, bus, db_session):
    r = apply_to(setup["st"], setup["job"]["id"])
    assert r.status_code == 202 and r.json()["status"] == "Pending"
    assert setup["st"].get("/students/me/applications").json() == []            # not in the database yet
    (topic, key, event), = [p for p in bus.published if p[0] == topics.APPLICATION_CREATED]
    assert key == str(r.json()["id"]) and event.payload["student_id"] == setup["student"]["id"]
    deliver(db_session, bus, topics.APPLICATION_CREATED)
    listed = setup["st"].get("/students/me/applications").json()
    assert [a["id"] for a in listed] == [r.json()["id"]] and listed[0]["applied_date"] == r.json()["applied_date"]


def test_the_same_application_event_delivered_twice_leaves_one_application(setup, bus, db_session):
    apply_to(setup["st"], setup["job"]["id"])
    deliver(db_session, bus, topics.APPLICATION_CREATED, times=3)
    assert len(setup["st"].get("/students/me/applications").json()) == 1
    assert resume_files(db_session) >= 1


def test_two_requests_racing_for_the_same_job_end_with_one_application_and_no_orphan_file(setup, bus, db_session):
    """Both pass the 'already applied?' check because neither is in the database yet; the unique index decides."""
    before = resume_files(db_session)
    first, second = apply_to(setup["st"], setup["job"]["id"]), apply_to(setup["st"], setup["job"]["id"])
    assert first.status_code == second.status_code == 202 and first.json()["id"] != second.json()["id"]
    deliver(db_session, bus, topics.APPLICATION_CREATED)
    assert [a["id"] for a in setup["st"].get("/students/me/applications").json()] == [first.json()["id"]]
    assert resume_files(db_session) == before + 1                               # the loser's file was removed


def test_when_kafka_is_down_applying_fails_cleanly_and_leaves_nothing_behind(setup, kafka_down, db_session):
    before = resume_files(db_session)
    r = apply_to(setup["st"], setup["job"]["id"])
    assert r.status_code == 503 and "try again" in r.json()["detail"]
    assert resume_files(db_session) == before and setup["st"].get("/students/me/applications").json() == []


def test_refused_applications_publish_nothing(setup, bus):
    apply_to(setup["st"], 99999999)
    setup["st"].post(f"/jobs/{setup['job']['id']}/apply", files={"resume": ("r.txt", b"x", "text/plain")})
    assert bus.published == []


# ---------- replacing a resume ----------

def test_replacing_a_resume_swaps_the_file_and_removes_the_old_one(setup, bus, db_session):
    app_id = apply_to(setup["st"], setup["job"]["id"]).json()["id"]
    deliver(db_session, bus, topics.APPLICATION_CREATED)
    old_path = db_session.applications.find_one({"_id": app_id})["resume_path"]
    r = setup["st"].put(f"/students/me/applications/{app_id}/resume", files={"resume": ("new.pdf", PDF + b"new", "application/pdf")})
    assert r.status_code == 202 and r.json()["resume_path"] != old_path
    assert db_session.applications.find_one({"_id": app_id})["resume_path"] == old_path   # not yet
    deliver(db_session, bus, topics.APPLICATION_UPDATED, times=2)                          # twice: still fine
    stored = db_session.applications.find_one({"_id": app_id})["resume_path"]
    assert stored == r.json()["resume_path"]
    from services import storage
    assert storage.read_resume(db_session, old_path) is None and storage.read_resume(db_session, stored) is not None


def test_you_cannot_replace_someone_elses_resume_or_upload_a_non_pdf(setup, bus, db_session):
    app_id = apply_to(setup["st"], setup["job"]["id"]).json()["id"]
    deliver(db_session, bus, topics.APPLICATION_CREATED)
    other, _ = student_client(setup["make_client"])
    pdf = {"resume": ("n.pdf", PDF, "application/pdf")}
    assert other.put(f"/students/me/applications/{app_id}/resume", files=pdf).status_code == 404
    assert setup["st"].put(f"/students/me/applications/{app_id}/resume", files={"resume": ("n.txt", b"x", "text/plain")}).status_code == 400
    assert setup["st"].put("/students/me/applications/99999999/resume", files=pdf).status_code == 404


# ---------- status change -> notification ----------

def _applied(setup, bus, db_session):
    app_id = apply_to(setup["st"], setup["job"]["id"]).json()["id"]
    deliver(db_session, bus, topics.APPLICATION_CREATED)
    return app_id


def test_a_status_change_notifies_the_student_exactly_once(setup, bus, db_session):
    app_id = _applied(setup, bus, db_session)
    assert setup["co"].put(f"/companies/me/applications/{app_id}/status", json={"status": "Reviewed"}).status_code == 200
    (topic, key, event), = [p for p in bus.published if p[0] == topics.APPLICATION_STATUS_CHANGED]
    assert event.payload["previous_status"] == "Pending" and event.payload["status"] == "Reviewed"
    assert setup["st"].get("/students/me/notifications").json() == []          # the worker has not run yet
    deliver(db_session, bus, topics.APPLICATION_STATUS_CHANGED, times=3)
    notes = setup["st"].get("/students/me/notifications").json()
    assert len(notes) == 1 and "is now Reviewed" in notes[0]["message"] and notes[0]["application_id"] == app_id


def test_setting_the_same_status_again_announces_nothing(setup, bus, db_session):
    app_id = _applied(setup, bus, db_session)
    setup["co"].put(f"/companies/me/applications/{app_id}/status", json={"status": "Declined"})
    count = len(bus.published)
    setup["co"].put(f"/companies/me/applications/{app_id}/status", json={"status": "Declined"})
    assert len(bus.published) == count


def test_the_status_change_still_succeeds_when_kafka_is_down(setup, bus, db_session):
    app_id = _applied(setup, bus, db_session)
    bus_module.use_bus(DownBus())
    r = setup["co"].put(f"/companies/me/applications/{app_id}/status", json={"status": "Reviewed"})
    assert r.status_code == 200 and r.json()["status"] == "Reviewed"           # saved; only the notification is missed


def test_notifications_belong_to_the_student_who_got_them(setup, bus, db_session):
    app_id = _applied(setup, bus, db_session)
    setup["co"].put(f"/companies/me/applications/{app_id}/status", json={"status": "Reviewed"})
    deliver(db_session, bus, topics.APPLICATION_STATUS_CHANGED)
    other, _ = student_client(setup["make_client"])
    assert other.get("/students/me/notifications").json() == []
    assert setup["co"].get("/students/me/notifications").status_code == 401


# ---------- registering ----------

def test_registering_only_queues_until_the_event_worker_writes_it(setup, bus, db_session):
    ev = post_event(setup["co"])
    r = setup["st"].post(f"/events/{ev['id']}/register")
    assert r.status_code == 202
    assert setup["st"].get("/students/me/registrations").json() == []
    deliver(db_session, bus, topics.EVENT_REGISTRATION_CREATED, times=2)
    assert [x["id"] for x in setup["st"].get("/students/me/registrations").json()] == [r.json()["id"]]


def test_when_kafka_is_down_registering_fails_cleanly(setup, kafka_down):
    ev = post_event(setup["co"])
    r = setup["st"].post(f"/events/{ev['id']}/register")
    assert r.status_code == 503 and setup["st"].get("/students/me/registrations").json() == []


# ---------- a new job -> search index ----------

def test_a_new_job_is_announced_and_the_worker_indexes_it_once(setup, bus, db_session):
    title = f"Indexed {uid()}"
    job = post_job(setup["co"], title=title, location="Palo Alto")
    (topic, key, event), = [p for p in bus.published if p[0] == topics.JOB_CREATED]
    assert key == str(job["id"]) and event.payload["job_id"] == job["id"]
    assert db_session.job_index.count_documents({"_id": job["id"]}) == 0
    deliver(db_session, bus, topics.JOB_CREATED, times=3)
    entries = list(db_session.job_index.find({"_id": job["id"]}))
    assert len(entries) == 1 and title.lower() in entries[0]["search_text"] and "palo alto" in entries[0]["search_text"]


def test_posting_a_job_still_works_when_kafka_is_down(setup, kafka_down):
    assert post_job(setup["co"])["id"]
