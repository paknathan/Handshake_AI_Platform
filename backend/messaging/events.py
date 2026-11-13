"""
The envelope every message uses. A message is JSON:

    {"event_id": "...", "type": "p05.application.created", "occurred_at": "2026-11-05T18:00:00.123Z",
     "trace_id": "...", "payload": {...}}

`event_id` is the idempotency key: it is created once, when the event is made, and never changes, so a
consumer that receives the same event twice (a producer retry, or Kafka redelivering after a crash) can
recognise it. `trace_id` ties the message to the request that caused it (core/tracing.py).
"""
import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

# The trace id of the request (or event) being handled, set by the HTTP middleware or the consumer; events made
# meanwhile carry it (core/tracing.py). Re-exported here because the messaging code and its tests use this name.
from core.tracing import current_trace_id  # noqa: E402


class MalformedEvent(Exception):
    """The bytes are not a valid event. Retrying can never fix this, so it goes straight to the dead-letter topic."""


@dataclass(frozen=True)
class Event:
    event_id: str
    type: str
    occurred_at: str
    trace_id: str
    payload: dict


def to_iso(moment: datetime) -> str:
    """A datetime as the text used in events: UTC, milliseconds, trailing Z."""
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def now_iso() -> str:
    return to_iso(datetime.now(timezone.utc))


def new_event(type: str, payload: dict, *, event_id: str | None = None, trace_id: str | None = None) -> Event:
    return Event(
        event_id=event_id or str(uuid.uuid4()),
        type=type,
        occurred_at=now_iso(),
        trace_id=trace_id or current_trace_id.get() or str(uuid.uuid4()),
        payload=payload,
    )


def encode(event: Event) -> bytes:
    return json.dumps(asdict(event), separators=(",", ":")).encode()


def decode(raw: bytes) -> Event:
    """Bytes from Kafka to an Event, or MalformedEvent if they are not one."""
    try:
        data = json.loads(raw)
        return Event(event_id=str(data["event_id"]), type=str(data["type"]), occurred_at=str(data["occurred_at"]),
                     trace_id=str(data["trace_id"]), payload=dict(data["payload"]))
    except (ValueError, KeyError, TypeError) as exc:
        raise MalformedEvent(f"not a valid event: {exc}") from exc


def parse_time(value: str) -> datetime:
    """The ISO time written by now_iso() (a trailing Z means UTC) as a timezone-aware datetime."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
