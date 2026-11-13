"""
Trace ids (Lab 2, Part 6). Every assistant request gets one id, and it travels with all the work the request causes:

    browser ─► gateway ─► assistant-svc ──HTTP, header X-Trace-Id──► job / event / student services
                              │                                          │
                              └── Kafka events (field trace_id) ◄────────┘   (e.g. a registration made by a tool)
                                         └─► workers (they set it again while handling the event)

The id lives in a context variable for the request (or the event) being handled: the HTTP middleware in
apps/factory.py and the Kafka consumer set it, messaging.events puts it into every event published meanwhile,
assistant/platform.py forwards it as a header, and log_event() writes it into every log line. So one id finds the
request, the downstream calls and the events in the logs of every service and worker.
"""
import contextvars
import json
import logging
import uuid

from core.redaction import redact

HEADER = "X-Trace-Id"

current_trace_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("trace_id", default=None)


def new_trace_id() -> str:
    return uuid.uuid4().hex


def get_trace_id() -> str | None:
    return current_trace_id.get()


def log_event(logger: logging.Logger, event: str, level: int = logging.INFO, **fields) -> None:
    """One JSON log line with the current trace id, secrets redacted (Guardrail 6)."""
    record = {"event": event, "trace_id": current_trace_id.get(), **fields}
    logger.log(level, redact(json.dumps(record, default=str)))


def configure_logging() -> None:
    """Make INFO lines visible in a service process (uvicorn only configures its own loggers). Idempotent."""
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s %(message)s")
