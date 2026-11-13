"""
Two small endpoints added for the Redux frontend (Phase 6):
  GET/DELETE /jobs/saved, /jobs/{id}/save   the "saved items" slice lists and removes saved jobs
  GET /assistant/conversation               the assistant slice rebuilds the chat thread after a page reload
"""
from helpers import company_client, post_job, student_client
from test_agent import FakeModel, call, say, use

from assistant import agent


def test_save_list_and_unsave_a_job(make_client):
    company, _ = company_client(make_client)
    first, second = post_job(company, title="Data intern"), post_job(company, title="ML intern")
    student, _ = student_client(make_client)
    assert student.get("/jobs/saved").json() == []
    assert student.post(f"/jobs/{first['id']}/save").status_code == 200
    assert student.post(f"/jobs/{second['id']}/save").status_code == 200
    saved = student.get("/jobs/saved").json()
    assert [j["title"] for j in saved] == ["ML intern", "Data intern"]          # most recently saved first
    assert student.delete(f"/jobs/{first['id']}/save").status_code == 204
    assert [j["id"] for j in student.get("/jobs/saved").json()] == [second["id"]]
    assert student.delete(f"/jobs/{first['id']}/save").status_code == 404      # not saved any more


def test_saved_jobs_are_private_and_need_a_login(make_client, anon):
    company, _ = company_client(make_client)
    job = post_job(company)
    alice, _ = student_client(make_client)
    bob, _ = student_client(make_client)
    alice.post(f"/jobs/{job['id']}/save")
    assert bob.get("/jobs/saved").json() == []
    assert bob.delete(f"/jobs/{job['id']}/save").status_code == 404           # bob cannot remove alice's
    assert anon.get("/jobs/saved").status_code == 401


def test_the_conversation_endpoint_shows_only_what_the_chat_shows(make_client, monkeypatch):
    client, _ = student_client(make_client)
    monkeypatch.setattr(agent, "_client", FakeModel(use(call("search_jobs", category="internship")), say("No internships found.")))
    client.post("/assistant/chat", json={"message": "find an internship"})
    body = client.get("/assistant/conversation").json()
    assert body.pop("usage")["context_tokens"] > 0
    assert body == {"messages": [{"role": "user", "text": "find an internship"},
                                 {"role": "assistant", "text": "No internships found."}], "pending_action": None}


def test_the_conversation_endpoint_is_empty_for_a_new_student(make_client, anon):
    client, _ = student_client(make_client)
    assert client.get("/assistant/conversation").json() == {"messages": [], "pending_action": None, "usage": None}
    assert anon.get("/assistant/conversation").status_code == 401
