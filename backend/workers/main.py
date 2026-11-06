"""
Run one worker:   WORKER=application KAFKA_BOOTSTRAP_SERVERS=localhost:9053 python -m workers.main

Reads the WORKER setting, joins that worker's Kafka consumer group, and handles messages one at a time until it
is told to stop (SIGTERM, as Docker and Kubernetes send). A heartbeat file is touched on every loop so the
container's health check can tell a stuck worker from a busy one.
"""
import logging
import signal
import threading
from pathlib import Path

from core.config import settings
from core.db import get_database, wait_ready
from messaging.bus import get_bus
from messaging.consumer import ConsumerRunner, KafkaSource, wait_for_topics
from messaging.idempotency import idempotent
from workers.registry import WORKERS

HEARTBEAT = Path("/tmp/p05-worker.alive")
log = logging.getLogger("worker")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s")
    if settings.worker_name not in WORKERS:
        raise SystemExit(f"WORKER must be one of {sorted(WORKERS)}, got {settings.worker_name!r}")
    if not settings.kafka_bootstrap_servers:
        raise SystemExit("KAFKA_BOOTSTRAP_SERVERS is not set")
    spec = WORKERS[settings.worker_name]

    db = get_database()
    wait_ready(db)  # wait for MongoDB if it is still starting; the handlers rely on its unique indexes existing first
    wait_for_topics(settings.kafka_bootstrap_servers, list(spec.handlers))   # Kafka and the topics may still be starting
    source = KafkaSource(settings.kafka_bootstrap_servers, spec.name, list(spec.handlers))
    runner = ConsumerRunner(source, {t: idempotent(spec.name, h) for t, h in spec.handlers.items()}, db, get_bus(),
                            group=spec.name, pause_before_commit=settings.worker_demo_pause_seconds)

    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    log.info("%s started: consuming %s", spec.name, ", ".join(spec.handlers))
    try:
        while not stop.is_set():
            HEARTBEAT.touch()
            runner.run_once(timeout=1.0)
    finally:
        source.close()
        log.info("%s stopped", spec.name)


if __name__ == "__main__":
    main()
