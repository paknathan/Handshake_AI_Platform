"""
The consumer loop every worker uses: read a message, handle it, and only then commit the offset.

What happens to one message:

    poll ──► decode ──► handler ──► (optional demo pause) ──► COMMIT offset
              │            │
        not an event    raised? retry up to `max_attempts` times with a short, growing wait
              │            │
              └────────────┴──► still failing: copy to the dead-letter topic (p05.dlq) with the reason,
                                then COMMIT, so one bad message can never block the ones behind it.

Why the commit comes last: the offset is the worker's bookmark. If it were saved before the work, a crash would
lose the message ("at most once"). Saving it after means a crash makes the message come back ("at least once"),
which is safe because the handlers are idempotent (see idempotency.py). A crash is any BaseException, or the process
being killed: the loop deliberately does not catch those, so nothing is committed.
"""
import logging
import time
from dataclasses import dataclass, field
from typing import Callable, Protocol

from pymongo.database import Database

from messaging import topics
from messaging.bus import Bus
from core.tracing import current_trace_id
from messaging.events import MalformedEvent, decode
from messaging.idempotency import Handler

log = logging.getLogger("messaging")


@dataclass
class Message:
    topic: str
    key: bytes | None
    value: bytes
    partition: int = 0
    offset: int = 0
    headers: list = field(default_factory=list)
    raw: object = None  # the client's own message object, needed to commit


class Source(Protocol):
    def poll(self, timeout: float) -> Message | None: ...
    def commit(self, message: Message) -> None: ...
    def close(self) -> None: ...


def wait_for_topics(bootstrap_servers: str, topic_names: list[str], *, admin=None, timeout: float = 180.0, pause: float = 3.0) -> None:
    """Wait until Kafka answers and every topic in `topic_names` exists. Called by a worker before it subscribes.

    In Kubernetes every pod starts at the same moment, so a worker can come up before the broker, and before the Job that creates the
    topics has finished. A consumer that subscribes to a topic that does not exist yet only notices it when its metadata refreshes, so
    it could miss messages for minutes. Waiting here makes the start deterministic. Raises TimeoutError after `timeout` seconds."""
    if admin is None:
        from confluent_kafka.admin import AdminClient
        admin = AdminClient({"bootstrap.servers": bootstrap_servers})
    deadline = time.monotonic() + timeout
    while True:
        try:
            missing = sorted(set(topic_names) - set(admin.list_topics(timeout=5).topics))
            if not missing:
                return
            log.warning("waiting for Kafka topics to be created: %s", ", ".join(missing))
        except Exception as exc:  # noqa: BLE001 - the broker is not reachable yet
            log.warning("waiting for Kafka (%s) ...", type(exc).__name__)
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Kafka or its topics were not ready after {timeout:.0f} s")
        time.sleep(pause)


class KafkaSource:
    """Reads from Kafka as one member of a consumer group. Offsets are committed by us, never automatically."""

    def __init__(self, bootstrap_servers: str, group: str, topic_names: list[str]):
        from confluent_kafka import Consumer
        self._consumer = Consumer({
            "bootstrap.servers": bootstrap_servers,
            "group.id": group,
            "enable.auto.commit": False,       # we commit, after the work is done
            "auto.offset.reset": "earliest",   # a new group starts from the beginning, not from "now"
            "client.id": f"p05-{group}",
            # Notice a topic created after we subscribed within seconds (the default is 5 minutes).
            "topic.metadata.refresh.interval.ms": 5000,
            # If a worker dies, Kafka hands its partitions to another member after this long without a heartbeat.
            # (The default is 45 s; 10 s keeps a crashed worker's messages from waiting that long.)
            "session.timeout.ms": 10000,
            # One message may take minutes (the memory worker waits for the model); allow 15 before the group
            # decides this consumer is stuck (the default is 5).
            "max.poll.interval.ms": 900000,
        })
        self._consumer.subscribe(topic_names)

    def poll(self, timeout: float) -> Message | None:
        raw = self._consumer.poll(timeout)
        if raw is None:
            return None
        if raw.error():
            log.warning("kafka error: %s", raw.error())
            return None
        return Message(topic=raw.topic(), key=raw.key(), value=raw.value(), partition=raw.partition(),
                       offset=raw.offset(), headers=raw.headers() or [], raw=raw)

    def commit(self, message: Message) -> None:
        self._consumer.commit(message=message.raw, asynchronous=False)

    def close(self) -> None:
        self._consumer.close()


class ConsumerRunner:
    def __init__(self, source: Source, handlers: dict[str, Handler], db: Database, bus: Bus, *, group: str,
                 max_attempts: int = 3, backoff_seconds: tuple[float, ...] = (0.5, 1.0),
                 pause_before_commit: float = 0.0, sleep: Callable[[float], None] = time.sleep):
        self.source, self.handlers, self.db, self.bus = source, handlers, db, bus
        self.group, self.max_attempts, self.backoff = group, max_attempts, backoff_seconds
        self.pause_before_commit, self.sleep = pause_before_commit, sleep

    def run_once(self, timeout: float = 1.0) -> bool:
        """Handle at most one message. Returns False if there was none."""
        message = self.source.poll(timeout)
        if message is None:
            return False
        self._process(message)
        return True

    def _process(self, message: Message) -> None:
        where = f"{message.topic}[{message.partition}]@{message.offset}"
        try:
            event = decode(message.value)
        except MalformedEvent as exc:
            log.error("[%s] %s is not a valid event, no retry: %s", self.group, where, exc)
            self._dead_letter(message, exc, attempts=0)
            return

        handler = self.handlers[message.topic]
        trace_token = current_trace_id.set(event.trace_id)  # the worker's work (and its log lines) join the request's trace
        try:
            self._handle(message, event, handler, where)
        finally:
            current_trace_id.reset(trace_token)

    def _handle(self, message: Message, event, handler: Handler, where: str) -> None:
        error: Exception | None = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                handler(self.db, event)
                error = None
                break
            except Exception as exc:  # noqa: BLE001 - any failure of the handler is retried, then dead-lettered
                error = exc
                log.warning("[%s] %s event=%s attempt %d/%d failed: %s", self.group, where, event.event_id,
                            attempt, self.max_attempts, exc)
                if attempt < self.max_attempts:
                    self.sleep(self.backoff[min(attempt - 1, len(self.backoff) - 1)])

        if error is not None:
            self._dead_letter(message, error, attempts=self.max_attempts)
            return
        if self.pause_before_commit > 0:
            log.warning("[%s] DEMO: event %s is written; pausing %.0f s BEFORE committing offset %s",
                        self.group, event.event_id, self.pause_before_commit, where)
            self.sleep(self.pause_before_commit)
        self.source.commit(message)
        log.info("[%s] %s event=%s trace=%s handled, offset committed", self.group, where, event.event_id, event.trace_id)

    def _dead_letter(self, message: Message, error: Exception, attempts: int) -> None:
        """Park the message on the dead-letter topic with the reason, then commit so the pipeline moves on.
        If even that fails we do NOT commit: the message comes back and we try again."""
        headers = [("x-original-topic", message.topic.encode()), ("x-consumer-group", self.group.encode()),
                   ("x-error", f"{type(error).__name__}: {error}".encode()[:500]), ("x-attempts", str(attempts).encode())]
        self.bus.send_raw(topics.DLQ, message.key, message.value, headers)
        self.source.commit(message)
        log.error("[%s] %s moved to %s after %d attempt(s): %s", self.group, f"{message.topic}@{message.offset}",
                  topics.DLQ, attempts, error)
