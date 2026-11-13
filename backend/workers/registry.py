"""
Which worker consumes which topic, and with what handler. This one table is the whole wiring: the real workers
(main.py) and the in-process mode (no Kafka) both read it.

A handler is `handler(db, event)`. It must be idempotent: Kafka delivers at least once, so it can be called twice
for the same event. The services functions it calls are written that way.
"""
from dataclasses import dataclass

from messaging import topics
from messaging.bus import Bus, InlineBus
from messaging.idempotency import Handler
from services import application_service, assistant_service, event_service, job_service, notification_service


@dataclass(frozen=True)
class WorkerSpec:
    name: str                       # also the Kafka consumer group: workers with the same name share the work
    handlers: dict[str, Handler]    # topic -> handler


WORKERS: dict[str, WorkerSpec] = {
    "application": WorkerSpec("p05-application-worker", {
        topics.APPLICATION_CREATED: lambda db, event: application_service.store_application(db, event.payload),
        topics.APPLICATION_UPDATED: lambda db, event: application_service.store_replaced_resume(db, event.payload),
    }),
    "notification": WorkerSpec("p05-notification-worker", {
        topics.APPLICATION_STATUS_CHANGED:
            lambda db, event: notification_service.record_status_change(db, event.event_id, event.payload),
    }),
    "event": WorkerSpec("p05-event-worker", {
        topics.EVENT_REGISTRATION_CREATED: lambda db, event: event_service.store_registration(db, event.payload),
    }),
    "job-index": WorkerSpec("p05-job-index-worker", {
        topics.JOB_CREATED: lambda db, event: job_service.index_job(db, event.payload),
    }),
    # The assistant's learned memory (Part 3): calls the model, so it runs here, never inside a chat request.
    "memory": WorkerSpec("p05-memory-worker", {
        topics.MEMORY_LEARN: lambda db, event: assistant_service.learn_memory(db, event.payload, event),
        topics.MEMORY_CONSOLIDATE: lambda db, event: assistant_service.consolidate_memory(db, event.payload, event),
    }),
}


def register_inline(bus: Bus) -> None:
    """With no Kafka configured the bus is in-process: attach every handler to it, so publishing an event runs the
    worker right away. Does nothing when a real broker is in use (then the worker containers do this job)."""
    if isinstance(bus, InlineBus):
        for spec in WORKERS.values():
            for topic, handler in spec.handlers.items():
                bus.subscribe(topic, spec.name, handler)
