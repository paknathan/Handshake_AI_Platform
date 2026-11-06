"""
The messaging core without a broker: the event envelope, idempotent consumers, and the consumer loop's
retry / dead-letter / commit-last behaviour, driven by a fake message source. These are the three failure
cases the lab asks for, as fast unit tests (the same cases are run against real Kafka by scripts/kafka_failures.py).
"""
import json

import pytest
from helpers import uid

from core import db as store
from messaging import events, topics
from messaging.bus import InlineBus
from messaging.consumer import ConsumerRunner, Message, wait_for_topics
from messaging.events import MalformedEvent, decode, encode, new_event
from messaging.idempotency import already_processed, idempotent


class FakeSource:
    """A queue of messages with a bookmark: poll() returns the first message that is not committed yet, so a
    message whose offset was never committed comes back, exactly as in Kafka after a crash."""

    def __init__(self, messages, committed=None):
        self.messages, self.committed = messages, committed if committed is not None else set()

    def poll(self, timeout):
        return next((m for m in self.messages if m.offset not in self.committed), None)

    def commit(self, message):
        self.committed.add(message.offset)

    def close(self):
        pass


def make_message(event, offset, topic=topics.JOB_CREATED):
    return Message(topic=topic, key=b"k", value=encode(event), offset=offset)


class Crash(BaseException):
    """Stands in for the process being killed: not an Exception, so nothing may catch it."""


def runner_for(source, handler, db, bus=None, **kwargs):
    return ConsumerRunner(source, {topics.JOB_CREATED: handler}, db, bus or InlineBus(), group="test-group",
                          sleep=lambda s: None, **kwargs)


def writer(db_session):
    """A handler that does what real handlers do: one idempotent write whose id comes from the event."""
    def handle(db, event):
        try:
            db.test_items.insert_one({"_id": event.payload["item"]})
        except store.DuplicateKeyError:
            pass
    return handle


# ---------- the envelope ----------

def test_an_event_survives_encoding_and_keeps_its_identity():
    e = new_event(topics.JOB_CREATED, {"job_id": 7})
    again = decode(encode(e))
    assert again == e and again.event_id and again.trace_id and again.occurred_at.endswith("Z")


@pytest.mark.parametrize("raw", [b"not json", b"[]", b"{}", b'{"event_id": 1}', json.dumps({"event_id": "x", "type": "t", "occurred_at": "t", "trace_id": "t", "payload": "no"}).encode()])
def test_bytes_that_are_not_an_event_are_rejected(raw):
    with pytest.raises(MalformedEvent):
        decode(raw)


def test_events_carry_the_trace_id_of_the_request_that_made_them():
    token = events.current_trace_id.set("trace-123")
    try:
        assert new_event(topics.JOB_CREATED, {}).trace_id == "trace-123"
    finally:
        events.current_trace_id.reset(token)


def test_the_topics_carry_the_pair_prefix():
    assert all(t.startswith("p05.") for t in topics.ALL) and topics.DLQ == "p05.dlq"


# ---------- idempotent consumers ----------

def test_the_same_event_handled_twice_changes_nothing_the_second_time(db_session):
    calls = []
    handler = idempotent("unit-consumer", lambda db, e: calls.append(e.event_id))
    e = new_event(topics.JOB_CREATED, {"item": uid()})
    handler(db_session, e)
    handler(db_session, e)
    assert calls == [e.event_id] and already_processed(db_session, "unit-consumer", e.event_id)


def test_each_consumer_keeps_its_own_record_of_what_it_handled(db_session):
    calls = []
    e = new_event(topics.JOB_CREATED, {})
    idempotent("consumer-a", lambda db, ev: calls.append("a"))(db_session, e)
    idempotent("consumer-b", lambda db, ev: calls.append("b"))(db_session, e)
    assert calls == ["a", "b"]


def test_a_failed_handler_is_not_recorded_so_it_runs_again(db_session):
    attempts = []

    def flaky(db, e):
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("first time fails")

    handler, e = idempotent("flaky-consumer", flaky), new_event(topics.JOB_CREATED, {})
    with pytest.raises(RuntimeError):
        handler(db_session, e)
    handler(db_session, e)
    assert len(attempts) == 2 and already_processed(db_session, "flaky-consumer", e.event_id)


# ---------- the consumer loop ----------

def test_a_handled_message_is_committed_after_the_work(db_session):
    order = []
    source = FakeSource([make_message(new_event(topics.JOB_CREATED, {"item": uid()}), 0)])
    source.commit = lambda m: order.append("commit")
    runner_for(source, lambda db, e: order.append("work"), db_session).run_once()
    assert order == ["work", "commit"]


def test_a_failing_handler_is_retried_a_bounded_number_of_times_then_succeeds(db_session):
    attempts = []

    def second_time_lucky(db, e):
        attempts.append(1)
        if len(attempts) < 2:
            raise RuntimeError("temporary")

    source = FakeSource([make_message(new_event(topics.JOB_CREATED, {}), 0)])
    bus = InlineBus()
    runner_for(source, second_time_lucky, db_session, bus).run_once()
    assert len(attempts) == 2 and source.committed == {0} and bus.raw == []


def test_failure_case_3_a_poison_message_is_dead_lettered_and_the_pipeline_continues(db_session):
    """Bounded retries, then the dead-letter topic; the message behind the poison one is still handled."""
    good_item, attempts = uid(), []

    def handler(db, e):
        attempts.append(e.payload.get("item"))
        if e.payload.get("poison"):
            raise ValueError("cannot process this one")
        writer(db)(db, e)

    poison = make_message(new_event(topics.JOB_CREATED, {"poison": True}), 0)
    good = make_message(new_event(topics.JOB_CREATED, {"item": good_item}), 1)
    source, bus = FakeSource([poison, good]), InlineBus()
    runner = runner_for(source, handler, db_session, bus, max_attempts=3)
    runner.run_once()   # the poison message: 3 attempts, then parked
    runner.run_once()   # the next one is not blocked

    assert attempts.count(None) == 3                                     # exactly max_attempts tries
    (topic, key, value, headers), = bus.raw
    assert topic == topics.DLQ and value == poison.value                 # the original bytes are kept
    meta = {k: v.decode() for k, v in headers}
    assert meta["x-original-topic"] == topics.JOB_CREATED and meta["x-attempts"] == "3" and "ValueError" in meta["x-error"]
    assert source.committed == {0, 1}
    assert db_session.test_items.count_documents({"_id": good_item}) == 1


def test_a_message_that_is_not_an_event_goes_straight_to_the_dead_letter_topic(db_session):
    source, bus = FakeSource([Message(topic=topics.JOB_CREATED, key=b"k", value=b"garbage", offset=0)]), InlineBus()
    handler_calls = []
    runner_for(source, lambda db, e: handler_calls.append(1), db_session, bus).run_once()
    assert handler_calls == [] and len(bus.raw) == 1 and source.committed == {0}
    assert dict(bus.raw[0][3])["x-attempts"] == b"0"                    # retrying could never help


def test_failure_case_2_a_crash_after_the_write_but_before_the_commit_replays_safely(db_session):
    """The worker is killed after writing but before committing. The message is redelivered; because the write is
    idempotent the database ends up with exactly one document: nothing lost, nothing duplicated."""
    item = uid()
    e = new_event(topics.JOB_CREATED, {"item": item})
    committed = set()
    write = idempotent("crashy-consumer", writer(db_session))

    first = FakeSource([make_message(e, 0)], committed)
    crash_runner = runner_for(first, write, db_session, pause_before_commit=30)
    crash_runner.sleep = lambda s: (_ for _ in ()).throw(Crash())       # "killed" during the pause, before commit
    with pytest.raises(Crash):
        crash_runner.run_once()
    assert db_session.test_items.count_documents({"_id": item}) == 1    # the write happened
    assert committed == set()                                           # the offset was NOT committed

    restarted = FakeSource([make_message(e, 0)], committed)             # a new worker, same bookmark
    assert runner_for(restarted, write, db_session).run_once() is True  # the message came back
    assert db_session.test_items.count_documents({"_id": item}) == 1    # still exactly one
    assert committed == {0}


def test_failure_case_1_the_same_event_delivered_twice_leaves_one_document(db_session):
    item = uid()
    e = new_event(topics.JOB_CREATED, {"item": item})
    source = FakeSource([make_message(e, 0), make_message(e, 1)])       # the producer sent it twice
    runner = runner_for(source, idempotent("dup-consumer", writer(db_session)), db_session)
    runner.run_once()
    runner.run_once()
    assert db_session.test_items.count_documents({"_id": item}) == 1 and source.committed == {0, 1}


def test_if_the_dead_letter_topic_is_down_the_message_is_not_committed(db_session):
    class BrokenBus(InlineBus):
        def send_raw(self, *a, **k):
            raise RuntimeError("DLQ unreachable")

    source = FakeSource([make_message(new_event(topics.JOB_CREATED, {}), 0)])

    def always_fails(db, e):
        raise ValueError("bad")

    with pytest.raises(RuntimeError):
        runner_for(source, always_fails, db_session, BrokenBus(), max_attempts=1).run_once()
    assert source.committed == set()                                    # it will be tried again, not lost


def test_the_compose_file_creates_exactly_the_topics_the_code_uses():
    """docker-compose.yml lists the topics to create; a name that drifted from topics.py would make a producer fail."""
    import pathlib
    compose = (pathlib.Path(__file__).resolve().parents[2] / "docker-compose.yml").read_text()
    loop = next(line for line in compose.splitlines() if "for topic in" in line)
    assert sorted(loop.split(" in ")[1].split("; do")[0].split()) == sorted(topics.ALL)


# ---------- starting before Kafka and its topics exist (Kubernetes starts every pod at once) ----------

class FakeAdmin:
    """Answers like Kafka while it comes up: unreachable, then reachable with some topics, then with all of them."""

    def __init__(self, *steps):
        self.steps, self.calls = list(steps), 0

    def list_topics(self, timeout):
        self.calls += 1
        step = self.steps.pop(0) if len(self.steps) > 1 else self.steps[0]
        if step is None:
            raise RuntimeError("broker not reachable")
        return type("Metadata", (), {"topics": {name: object() for name in step}})()


def test_a_worker_waits_for_kafka_and_every_topic_before_it_subscribes():
    wanted = [topics.APPLICATION_CREATED, topics.APPLICATION_UPDATED]
    admin = FakeAdmin(None, None, [topics.APPLICATION_CREATED], [topics.APPLICATION_CREATED, topics.APPLICATION_UPDATED])
    wait_for_topics("unused:9092", wanted, admin=admin, timeout=5, pause=0)
    assert admin.calls == 4                       # unreachable twice, one topic missing once, then everything there


def test_it_gives_up_after_the_timeout_if_the_topics_never_appear():
    admin = FakeAdmin([topics.APPLICATION_CREATED])
    with pytest.raises(TimeoutError, match="not ready"):
        wait_for_topics("unused:9092", [topics.APPLICATION_UPDATED], admin=admin, timeout=0.05, pause=0.01)
