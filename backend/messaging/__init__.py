"""
Asynchronous messaging with Kafka.

    topics       the topic names
    events       the message envelope (event_id, trace_id, payload)
    bus          publishing: to Kafka, or in-process when no broker is configured
    idempotency  handling the same event twice changes nothing
    consumer     the worker loop: handle, retry, dead-letter, and commit last

This package knows nothing about jobs or applications; the business handlers live in workers/ and call services/.
"""
from messaging.bus import PublishError, publish
from messaging.events import Event

__all__ = ["Event", "PublishError", "publish"]
