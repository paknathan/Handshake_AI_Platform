"""
Lab 2, Part 6: token tracking, compaction, tracing and the guardrails added for it. A scripted model stands in for
Ollama (it may report token counts like Ollama does), so these run without a model.
"""
import time

import httpx
import pytest
from helpers import company_client, post_job, student_client
from test_agent import FakeModel, call, say, use

from assistant import agent, compaction, tools
from assistant.agent import RunStats, run_assistant
from assistant.platform import HttpPlatform, use_platform
from core.exceptions import ServiceUnavailableError
from core.redaction import redact, redact_count
from core.tracing import HEADER, current_trace_id
from messaging.bus import InlineBus
from messaging.consumer import ConsumerRunner, Message
from messaging.events import encode, new_event


class CountingModel(FakeModel):
    """A FakeModel that reports token counts and timings the way OllamaModelClient does."""

    def __init__(self, *replies, prompt_tokens=1200, completion_tokens=40, model_ms=5.0):
        super().__init__(*replies)
        self.usage = {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens, "total_ms": model_ms}

    def complete(self, messages, tools=None):
        time.sleep(self.usage["total_ms"] / 1000)  # take as long as it claims the model worked
        return {**super().complete(messages, tools), "usage": dict(self.usage)}


@pytest.fixture
def model(monkeypatch):
    def install(m):
        monkeypatch.setattr(agent, "_client", m)
        return m
    return install


# ---------- token tracking ----------

def test_every_reply_reports_tokens_and_the_context_percentage(make_client, model):
    client, _ = student_client(make_client)
    model(CountingModel(say("Hi!"), prompt_tokens=2000, completion_tokens=48))
    body = client.post("/assistant/chat", json={"message": "hello"}).json()
    usage = body["usage"]
    assert usage["prompt_tokens"] == 2000 and usage["completion_tokens"] == 48 and usage["reported_by_model"] is True
    assert usage["context_tokens"] == 2048 and usage["context_window"] == 8192 and usage["context_percent"] == 25.0
    assert usage["warning"] is False
    assert client.get("/assistant/conversation").json()["usage"]["context_tokens"] == 2048   # survives a page reload


def test_above_70_percent_the_reply_carries_a_warning(make_client, model):
    client, _ = student_client(make_client)
    model(CountingModel(say("ok"), prompt_tokens=6000, completion_tokens=100))
    usage = client.post("/assistant/chat", json={"message": "hello"}).json()["usage"]
    assert usage["context_percent"] == 74.5 and usage["warning"] is True


def test_without_reported_counts_the_estimate_is_used():
    stats = RunStats()
    run_assistant("hello", [], client=FakeModel(say("Hi there")), stats=stats)
    call_ = stats.model_calls[0]
    assert call_["prompt_tokens"] is None and call_["estimated_prompt_tokens"] > 100     # system prompt + tool schemas


# ---------- compaction ----------

def _long_conversation(client, n=3):
    for i in range(n):  # small talk, so the agent does not insist on a search
        client.post("/assistant/chat", json={"message": f"hello, note number {100 + i}"})


def test_compact_command_replaces_the_history_with_a_summary_and_reports_tokens(make_client, db_session, model):
    client, s = student_client(make_client)
    model(CountingModel(say("Job 100 is a data internship at Acme in San Jose. " * 20)))
    _long_conversation(client)
    before = len(db_session.conversations.find_one({"_id": s["id"]})["messages"])
    model(FakeModel(say("Student preferences: San Jose\nJobs discussed:\n- ID 100 Data intern, Acme\nCurrent request: none")))
    reply = client.post("/assistant/chat", json={"message": "/compact"}).json()["reply"]
    assert reply.startswith("**Compacted the conversation:**") and "ID 100 Data intern, Acme" in reply
    stored = db_session.conversations.find_one({"_id": s["id"]})["messages"]
    assert before == 6 and len(stored) == 2 and compaction.is_summary(stored[0])
    record = db_session.compactions.find_one({"student_id": s["id"]})
    assert record["reason"] == "command" and record["after_tokens"] < record["before_tokens"]
    shown = client.get("/assistant/conversation").json()["messages"]
    assert len(shown) == 1 and shown[0]["text"].startswith("Earlier messages were summarized")


def test_recall_after_compaction_the_summary_is_what_the_model_sees(make_client, model):
    client, _ = student_client(make_client)
    model(CountingModel(say("Noted, job 100.")))
    _long_conversation(client)
    model(FakeModel(say("Jobs discussed:\n- ID 100 Data intern, Acme")))
    client.post("/assistant/chat", json={"message": "/compact"})
    later = model(FakeModel(say("Earlier we discussed job 100.")))
    client.post("/assistant/chat", json={"message": "which job did we discuss first?"})
    sent = [m["content"] for m in later.seen[-1] if m["role"] != "system"]
    assert sent[0].startswith(compaction.SUMMARY_PREFIX) and "ID 100" in sent[0]
    assert sent[-1] == "which job did we discuss first?" and len(sent) == 3


def test_compaction_happens_on_its_own_above_the_threshold(make_client, db_session, model):
    client, s = student_client(make_client)
    model(CountingModel(say("long answer"), prompt_tokens=5200, completion_tokens=100))   # 64.7 % >= 60 %
    _long_conversation(client, n=2)
    model(FakeModel(say("Jobs discussed:\n- ID 100")))
    body = client.post("/assistant/chat", json={"message": "and now?"}).json()
    assert body["reply"].startswith("(I summarized our earlier conversation")
    assert db_session.compactions.find_one({"student_id": s["id"]})["reason"] == "auto"


def test_a_failed_compaction_keeps_the_history(make_client, db_session, model):
    client, s = student_client(make_client)
    model(FakeModel(say("hi")))
    _long_conversation(client, n=2)

    class Down:
        def complete(self, messages, tools=None):
            raise ConnectionError("Ollama is down")
    model(Down())
    assert "unchanged" in client.post("/assistant/chat", json={"message": "/compact"}).json()["reply"]
    assert len(db_session.conversations.find_one({"_id": s["id"]})["messages"]) == 4


# ---------- tracing ----------

def test_each_request_is_traced_with_time_per_stage(make_client, db_session, model):
    client, s = student_client(make_client)
    company, _ = company_client(make_client)
    post_job(company, category="internship")
    model(CountingModel(use(call("search_jobs", category="internship")), say("Found one."), model_ms=3.0))
    r = client.post("/assistant/chat", json={"message": "find an internship"})
    trace_id = r.json()["trace_id"]
    assert r.headers[HEADER] == trace_id                                 # the id the middleware gave the request
    trace = db_session.traces.find_one({"_id": trace_id})
    assert trace["status"] == "ok" and trace["student_id"] == s["id"] and trace["tools"] == ["search_jobs"]
    assert set(trace["stages"]) == {"queue_wait", "model_inference", "tool_execution", "database", "other"}
    assert trace["stages"]["model_inference"] == pytest.approx(6.0, abs=0.01)  # 2 model calls x 3 ms (the model's own time)
    assert trace["stages"]["queue_wait"] >= 0
    assert trace["stages"]["tool_execution"] > 0 and trace["stages"]["database"] > 0
    assert trace["model_calls"] == 2 and abs(sum(trace["stages"].values()) - trace["total_ms"]) < 1


def test_a_failed_request_is_traced_as_failed(make_client, db_session, model):
    client, _ = student_client(make_client)

    class Down:
        def complete(self, messages, tools=None):
            raise ConnectionError("Ollama is down")
    model(Down())
    body = client.post("/assistant/chat", json={"message": "hello"}).json()
    trace = db_session.traces.find_one({"_id": body["trace_id"]})
    assert trace["status"] == "error" and "Ollama is down" in trace["error"]


def test_the_trace_id_goes_to_the_other_services_and_into_kafka_events():
    seen = {}

    def handler(request):
        seen["header"] = request.headers.get(HEADER)
        return httpx.Response(200, json=[])
    platform = HttpPlatform({"job": "http://job"}, client=httpx.Client(transport=httpx.MockTransport(handler)))
    token = current_trace_id.set("trace-abc")
    try:
        platform.search_jobs(title="data")
        assert new_event("p05.job.created", {}).trace_id == "trace-abc"
    finally:
        current_trace_id.reset(token)
    assert seen["header"] == "trace-abc"


def test_a_service_answers_with_the_trace_id_it_was_given(make_client):
    client = make_client()
    r = client.get("/jobs", headers={HEADER: "given-by-the-assistant"})
    assert r.headers[HEADER] == "given-by-the-assistant"


def test_a_worker_handles_an_event_under_the_events_trace_id(db_session):
    seen = []

    class Source:
        def __init__(self, messages):
            self.messages = messages

        def poll(self, timeout):
            return self.messages.pop(0) if self.messages else None

        def commit(self, message):
            pass
    event = new_event("p05.job.created", {}, trace_id="trace-from-request")
    runner = ConsumerRunner(Source([Message("p05.job.created", b"k", encode(event))]),
                            {"p05.job.created": lambda db, e: seen.append(current_trace_id.get())}, db_session, InlineBus(),
                            group="g")
    runner.run_once()
    assert seen == ["trace-from-request"] and current_trace_id.get() is None


# ---------- guardrails added in Part 6 ----------

def test_guardrail_3_personal_tools_need_a_logged_in_student():
    stats = RunStats()
    model = FakeModel(use(call("get_student_preferences")), say("I can't see your preferences."))
    run_assistant("what are my preferences?", [], student_id=None, client=model, stats=stats)
    assert stats.tool_runs == [{"name": "get_student_preferences", "ms": 0.0, "retries": 0, "blocked": "not_logged_in"}]
    assert agent.NOT_LOGGED_IN in model.seen[-1][-1]["content"]


def test_guardrail_6_secrets_are_redacted_from_replies_and_tool_results():
    text, n = redact_count("password=hunter22 and api_key: sk-abcdefghijklmnopqrstuv, Bearer abcdefghijklmnop")
    assert n == 3 and "hunter22" not in text and "sk-abc" not in text and "abcdefghijklmnop" not in text
    assert redact("mongodb://handshake:changeme@mongo:27017/") == "mongodb://[REDACTED]@mongo:27017/"
    stats = RunStats()
    reply = run_assistant("hello", [], client=FakeModel(say("Your token: eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0.SflKxwRJSMeKKF2QT4f")),
                          stats=stats)
    assert "eyJ" not in reply and stats.redactions == 1


def test_guardrail_7_a_recoverable_tool_failure_is_retried_exactly_once(monkeypatch):
    monkeypatch.setattr(tools, "RETRY_PAUSE_SECONDS", 0)

    class Flaky:
        calls = 0

        def search_jobs(self, **filters):
            Flaky.calls += 1
            if Flaky.calls == 1:
                raise ServiceUnavailableError("job service did not answer")
            return [{"id": 1, "title": "Data intern", "company_name": "Acme", "location": "San Jose",
                     "category": "internship", "salary": None, "deadline": None}]
    use_platform(Flaky())
    try:
        stats = RunStats()
        run_assistant("find an internship", [], client=FakeModel(use(call("search_jobs")), say("Found it.")), stats=stats)
    finally:
        use_platform(None)
    assert Flaky.calls == 2 and stats.tool_runs[0]["retries"] == 1


def test_guardrail_7_a_second_failure_is_not_retried_again(monkeypatch):
    monkeypatch.setattr(tools, "RETRY_PAUSE_SECONDS", 0)

    class Down:
        calls = 0

        def search_jobs(self, **filters):
            Down.calls += 1
            raise ServiceUnavailableError("down")
    use_platform(Down())
    try:
        stats = RunStats()
        run_assistant("find an internship", [], client=FakeModel(use(call("search_jobs")), say("Sorry.")), stats=stats)
    finally:
        use_platform(None)
    assert Down.calls == 2 and stats.tool_runs[0]["retries"] == 1


def test_guardrail_7_the_turn_stops_at_its_deadline():
    class Slow(FakeModel):
        def complete(self, messages, tools=None):
            time.sleep(0.03)
            return super().complete(messages, tools)
    stats = RunStats()
    reply = run_assistant("find an internship", [], client=Slow(use(call("search_jobs", category="internship"))), stats=stats,
                          timeout=0.05)
    assert reply == agent.TIMEOUT_REPLY and stats.timed_out and stats.iterations < agent.MAX_ITERATIONS
