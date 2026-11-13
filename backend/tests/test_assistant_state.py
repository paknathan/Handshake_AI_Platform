"""
Assistant chat state lives in MongoDB (`conversations`), not in the process, so any replica of
the assistant service can continue a chat. These tests look at what is stored.
"""
from datetime import timedelta

import pytest
from helpers import student_client
from test_agent import FakeModel, _job_for_saving, call, say, use

from assistant import agent
from core.db import utcnow


@pytest.fixture
def fake_model(monkeypatch):
    def install(*replies):
        model = FakeModel(*replies)
        monkeypatch.setattr(agent, "_client", model)
        return model
    return install


def _stored(db_session, student_id):
    return db_session.conversations.find_one({"_id": student_id})


def test_the_conversation_is_stored_in_mongodb_and_feeds_later_messages(make_client, db_session, fake_model):
    client, s = student_client(make_client)
    model = fake_model(say("Hi Ada!"), say("You said hello before."))
    assert client.post("/assistant/chat", json={"message": "hello"}).json()["reply"] == "Hi Ada!"
    row = _stored(db_session, s["id"])
    assert [m["role"] for m in row["messages"]] == ["user", "assistant"] and row["pending"] is None
    assert row["lease_until"] is None

    client.post("/assistant/chat", json={"message": "what did I say?"})
    sent = [m["content"] for m in model.seen[-1] if m["role"] != "system"]
    assert sent == ["hello", "Hi Ada!", "what did I say?"]          # the earlier turn came back from the database


def test_a_pending_confirmation_waits_in_the_database_and_any_process_can_finish_it(make_client, db_session, fake_model):
    client, s = student_client(make_client)
    job_id = _job_for_saving(make_client)
    fake_model(use(call("save_job_or_event", item_type="job", item_id=job_id)), say("Saved."))
    client.post("/assistant/chat", json={"message": f"save job {job_id}"})
    pending = _stored(db_session, s["id"])["pending"]
    assert pending["call"]["name"] == "save_job_or_event" and pending["user_message"] == f"save job {job_id}"

    # a different "replica" (a fresh client with the same login cookie) answers the question
    other = make_client()
    other.cookies.update(client.cookies)
    body = other.post("/assistant/confirm", json={"approved": True}).json()
    assert (body["reply"], body["pending_action"]) == ("Saved.", None) and body["trace_id"]
    assert _stored(db_session, s["id"])["pending"] is None


def test_a_second_message_while_one_is_being_answered_is_refused_not_raced(make_client, db_session, fake_model):
    client, s = student_client(make_client)
    fake_model(say("ok"))
    client.post("/assistant/chat", json={"message": "hello"})
    db_session.conversations.update_one({"_id": s["id"]}, {"$set": {"lease_until": utcnow() + timedelta(seconds=60)}})
    r = client.post("/assistant/chat", json={"message": "again"})
    assert r.status_code == 400 and "still being answered" in r.json()["detail"]
    db_session.conversations.update_one({"_id": s["id"]}, {"$set": {"lease_until": utcnow() - timedelta(seconds=1)}})
    assert client.post("/assistant/chat", json={"message": "again"}).status_code == 200   # an expired lease frees itself


def test_a_failed_request_releases_the_conversation(make_client, db_session, monkeypatch):
    client, s = student_client(make_client)

    class Broken:
        def complete(self, messages, tools=None):
            raise RuntimeError("model is down")

    monkeypatch.setattr(agent, "_client", Broken())
    assert client.post("/assistant/chat", json={"message": "hello"}).status_code in (200, 500)
    assert _stored(db_session, s["id"])["lease_until"] is None      # never left locked
