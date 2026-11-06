"""
Idempotent consumers: handling the same event twice must change nothing the second time.

Kafka guarantees an event is delivered AT LEAST once, never exactly once: if a worker dies after writing to the
database but before it commits its offset, the event comes back. Two things make that safe:

  1. The writes themselves are idempotent (the document id comes from the event, and a unique index refuses a
     second copy). This is the real guarantee.
  2. `idempotent()` below also remembers which events a consumer already handled (collection `processed_events`),
     so a duplicate is recognised and skipped without touching the business data at all, and so the duplicate is
     visible (in the log and in the collection). The record is written AFTER the handler succeeds; if the worker
     crashes between the two, the handler simply runs again and its idempotent writes absorb it.
"""
import logging
from typing import Callable

from pymongo.database import Database

from core import db as store
from messaging.events import Event

log = logging.getLogger("messaging")
Handler = Callable[[Database, Event], None]


def _key(consumer: str, event_id: str) -> str:
    return f"{consumer}:{event_id}"


def already_processed(db: Database, consumer: str, event_id: str) -> bool:
    return db.processed_events.count_documents({"_id": _key(consumer, event_id)}, limit=1) > 0


def mark_processed(db: Database, consumer: str, event_id: str) -> None:
    try:
        db.processed_events.insert_one({"_id": _key(consumer, event_id), "consumer": consumer, "event_id": event_id,
                                        "processed_at": store.utcnow()})
    except store.DuplicateKeyError:
        pass  # another copy of this worker recorded it first: fine


def idempotent(consumer: str, handler: Handler) -> Handler:
    """Wrap a handler so an event this consumer has already handled is skipped."""
    def run(db: Database, event: Event) -> None:
        if already_processed(db, consumer, event.event_id):
            log.info("[%s] duplicate event %s skipped (already processed)", consumer, event.event_id)
            return
        handler(db, event)
        mark_processed(db, consumer, event.event_id)
    return run
