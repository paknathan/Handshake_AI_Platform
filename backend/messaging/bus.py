"""
Publishing events. Services call `publish(topic, key, payload)`; which bus carries it depends on settings:

  * KAFKA_BOOTSTRAP_SERVERS set  -> KafkaBus: the message goes to Kafka and a worker handles it later.
  * not set                      -> InlineBus: the worker handlers run right away, inside the same process.
                                    This keeps the all-in-one app (main.py) and the tests working without a broker,
                                    and the behaviour is the same as the real thing, just without the delay.

`key` decides the partition: messages with the same key always go to the same partition, so all events about one
application stay in order. `publish` returns only when Kafka has acknowledged the message (acks=all), so a 202
reply from the API really means "your request is safely queued".
"""
import logging
from typing import Protocol

from core.config import settings
from core.db import get_database
from messaging.events import Event, encode, new_event
from messaging.idempotency import Handler, idempotent

log = logging.getLogger("messaging")


class PublishError(Exception):
    """Kafka did not acknowledge the message (broker down or too slow). Nothing was queued."""


class Bus(Protocol):
    def publish(self, topic: str, key: str, event: Event) -> None: ...
    def send_raw(self, topic: str, key: bytes | None, value: bytes, headers: list[tuple[str, bytes]]) -> None: ...


class KafkaBus:
    def __init__(self, bootstrap_servers: str):
        from confluent_kafka import KafkaException, Producer  # imported here so services without Kafka never need it
        self._kafka_exception = KafkaException
        self._producer = Producer({
            "bootstrap.servers": bootstrap_servers,
            "client.id": "p05-publisher",
            "acks": "all",                  # the broker confirms before we answer the client
            "enable.idempotence": True,     # a retry inside the client can never create a duplicate
            "message.timeout.ms": 10000,    # give up (and tell the caller) after 10 s
        })

    def publish(self, topic: str, key: str, event: Event) -> None:
        self.send_raw(topic, key.encode(), encode(event),
                      [("event_id", event.event_id.encode()), ("trace_id", event.trace_id.encode())])

    def send_raw(self, topic: str, key: bytes | None, value: bytes, headers: list[tuple[str, bytes]]) -> None:
        failures: list = []

        def on_delivery(err, _msg):
            if err is not None:
                failures.append(err)

        try:
            self._producer.produce(topic, key=key, value=value, headers=headers, on_delivery=on_delivery)
        except (BufferError, self._kafka_exception) as exc:
            raise PublishError(f"could not queue a message on {topic}: {exc}") from exc
        if self._producer.flush(10) > 0 or failures:
            raise PublishError(f"Kafka did not acknowledge the message on {topic}: {failures or 'timed out'}")


class InlineBus:
    """No broker: handlers run immediately in this process. Also records what was published, for tests."""

    def __init__(self):
        self.subscribers: dict[str, list[Handler]] = {}
        self.published: list[tuple[str, str, Event]] = []
        self.raw: list[tuple[str, bytes | None, bytes, list]] = []

    def subscribe(self, topic: str, consumer: str, handler: Handler) -> None:
        self.subscribers.setdefault(topic, []).append(idempotent(consumer, handler))

    def publish(self, topic: str, key: str, event: Event) -> None:
        self.published.append((topic, key, event))
        for handler in self.subscribers.get(topic, []):
            handler(get_database(), event)

    def send_raw(self, topic: str, key: bytes | None, value: bytes, headers: list[tuple[str, bytes]]) -> None:
        self.raw.append((topic, key, value, headers))


_bus: Bus | None = None


def get_bus() -> Bus:
    """The process-wide bus, chosen from the settings the first time it is needed."""
    global _bus
    if _bus is None:
        _bus = KafkaBus(settings.kafka_bootstrap_servers) if settings.kafka_bootstrap_servers else InlineBus()
    return _bus


def use_bus(bus: Bus | None) -> None:
    """Replace the bus (tests); None goes back to choosing from the settings."""
    global _bus
    _bus = bus


def publish(topic: str, key, payload: dict) -> Event:
    """Create an event with `payload`, send it to `topic`, and return it. Raises PublishError if it was not queued."""
    event = new_event(topic, payload)
    get_bus().publish(topic, str(key), event)
    log.info("published %s key=%s event_id=%s", topic, key, event.event_id)
    return event
