# Kafka: asynchronous messaging (Lab 2, Part 2)

How the platform uses Kafka, why, and what happens when things go wrong. The code is in `backend/messaging/`
(the plumbing), `backend/workers/` (the consumers) and the producer functions in `backend/services/`.

## Why

A student clicking **Apply** should get an answer quickly, and the slower or failure-prone work should happen
behind it. So the API **validates the request, queues an event on Kafka and replies `202 Accepted`**; a **worker**
reads the event and does the database write. If a worker is slow, busy or down, requests are still accepted and
wait safely in Kafka (not lost) until a worker catches up.

## Architecture

![Kafka architecture](diagrams/kafka-architecture.png)

The same picture as a live diagram (GitHub draws it):

```mermaid
flowchart LR
    Browser --> Gateway["nginx gateway<br/>(p05-frontend)"]
    Gateway --> AppSvc["application-svc"]
    Gateway --> EventSvc["event-svc"]
    Gateway --> JobSvc["job-svc"]

    AppSvc -- "application.created<br/>application.updated<br/>application.status_changed" --> Kafka[("Kafka<br/>p05-kafka<br/>KRaft, 3 partitions per topic")]
    EventSvc -- "event.registration_created" --> Kafka
    JobSvc -- "job.created" --> Kafka

    Kafka --> AppWorker["application-worker"]
    Kafka --> NotifyWorker["notification-worker"]
    Kafka --> EventWorker["event-worker"]
    Kafka --> IndexWorker["job-index-worker"]

    AppWorker --> Mongo[("MongoDB")]
    NotifyWorker --> Mongo
    EventWorker --> Mongo
    IndexWorker --> Mongo

    AppWorker -. "failed for good" .-> DLQ[("p05.dlq<br/>dead-letter topic")]
    NotifyWorker -. "failed for good" .-> DLQ
    EventWorker -. "failed for good" .-> DLQ
    IndexWorker -. "failed for good" .-> DLQ
```

## The flows

| Topic | Producer (API) | Consumer (worker) | Message key | What the worker does |
|---|---|---|---|---|
| `p05.application.created` | application-svc, when a student applies | application-worker | application id | Writes the application (`application_service.store_application`) |
| `p05.application.updated` | application-svc, when a student replaces a resume | application-worker | application id | Points the application at the new resume and deletes the old file (`store_replaced_resume`) |
| `p05.application.status_changed` | application-svc, when a company changes a status | notification-worker | application id | Creates a notification for the student (`notification_service.record_status_change`); the student reads it at `GET /students/me/notifications` |
| `p05.event.registration_created` | event-svc, when a student registers | event-worker | registration id | Writes the registration (`event_service.store_registration`) |
| `p05.job.created` | job-svc, when a company posts a job | job-index-worker | job id | Builds the search entry in `job_index` (`job_service.index_job`) |
| `p05.dlq` | any worker | nobody (read by hand: `make dlq`) | original key | Holds messages that failed for good, with the reason |

Every message is JSON with an **`event_id`** (the idempotency key), a `trace_id`, the time and a `payload`
(`backend/messaging/events.py`). The key decides the partition, so all events about one application stay in order.
Each topic has 3 partitions, so up to three copies of a worker can share the load.

**Two patterns.** *Apply* and *register* are **write-behind**: the API only queues, the worker writes (so the API
cannot lose a request by crashing between two writes). *Status change* and *new job* are **announcements**: the API
saves the change itself, then tells the workers (the company's own request must not fail because a notification
could not be sent).

## What happens when a student applies

1. `POST /api/jobs/7/apply` reaches application-svc. It checks the job, the deadline, "already applied?" and that the
   file is a PDF, stores the resume in GridFS, gives the application its id, and publishes `application.created`.
2. The publish returns only when Kafka has **acknowledged** it (`acks=all`). Then the API replies `202` with the
   application as `Pending`. If Kafka cannot take it, the API deletes the file it just stored and replies `503`
   ("please try again"): nothing is half-done.
3. The application-worker reads the message, writes the application to MongoDB, **then** commits its Kafka offset.
4. The student's *My applications* page shows it. This takes a few milliseconds (the worker log shows the write and the
   commit 2 ms apart).

## Reliability rules

| Rule | Where | Why |
|---|---|---|
| The API waits for Kafka's acknowledgement (`acks=all`, idempotent producer) | `messaging/bus.py` | A `202` means "safely queued", not "hopefully queued" |
| The worker commits its offset **after** the database write | `messaging/consumer.py` | A crash then makes the message come back instead of vanishing ("at least once") |
| Handlers are **idempotent** | `services/*` (`store_*`), `messaging/idempotency.py` | "At least once" means a message can arrive twice; the second time must change nothing |
| A failing handler is retried 3 times (0.5 s, then 1 s apart) | `ConsumerRunner` | Most failures are temporary |
| After that, or if the bytes are not a valid event, the message goes to `p05.dlq` with the reason, and is committed | `ConsumerRunner._dead_letter` | One bad message must never block the ones behind it |
| A dead worker's partitions move to another worker after 10 s without a heartbeat | `KafkaSource` (`session.timeout.ms`) | Failover without waiting the default 45 s |

**How idempotency works.** Two layers. (1) The writes cannot duplicate: the document id comes from the event, and a
unique index allows one application per (student, job) and one registration per (student, event). (2)
`processed_events` records which events a consumer handled, so a repeat is recognised and skipped (and visible in the
log). If a worker crashes between the write and that record, the handler simply runs again and layer 1 absorbs it.

## The three failure cases (run against real Kafka)

`make failures` (script `scripts/kafka_failures.py`; transcript in `docs/lab2/evidence/kafka_failures.txt`, also appended
to `RUN_LOG.txt`). The same three cases are fast unit tests in `backend/tests/test_messaging.py`.

| # | What is done | What the evidence shows |
|---|---|---|
| 1 | The same event (same `event_id`, same key) is published twice | Two copies were read and committed; MongoDB holds **1** application; the log says `duplicate event ... skipped (already processed)` |
| 2 | The worker is **killed between the database write and the offset commit** (a 25 s demo pause makes that window easy to hit) | While paused, Kafka still counts the message as unread; after `docker kill` the application is **in MongoDB** but the bookmark did not move; after the restart the message **came back**, was recognised as a duplicate, committed, and the database still has **1** application. So it was neither lost nor duplicated |
| 3 | A poison message (an event that always fails) and one that is not JSON, followed by a good application | The failing event got **3 attempts** and went to `p05.dlq` (headers show the reason and `x-attempts:3`); the non-JSON bytes went there at once (`x-attempts:0`, retrying cannot help); the good application behind them was **stored**, so the pipeline kept going |

## On Kubernetes (AWS)

In the cluster Kafka is a StatefulSet with its own EBS disk, reachable only inside the cluster as `p05-kafka:9092` (no public address),
and a Job creates the topics. The workers are Deployments (the application worker runs 2 copies that share the partitions). The failure cases
run there too, with real pod kills: `make aws-failures` (see `docs/lab2/aws-runbook.md` and `docs/lab2/kubernetes.md`).

## Operating it

```bash
make up          # builds everything and starts Kafka, the topics, the four workers, the services
make failures    # the three failure cases
make dlq         # what is on the dead-letter topic
docker logs -f p05-application-worker      # watch a worker: "handled, offset committed", retries, dead-lettering
docker exec p05-kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --all-groups   # lag per group
```

Without Kafka (`KAFKA_BOOTSTRAP_SERVERS` empty, as in the tests and `uvicorn main:app`) the handlers run inside the same
process when an event is published. It is the same code and the same rules, minus the delay.

## Honest limits

- **Announcements are not transactional.** For *status changed* and *job created* the API saves first and publishes after;
  if Kafka is down at that moment the change stands but the event is lost (logged). A transactional outbox would fix it.
- **One broker, one replica.** Fine for the lab; real deployments run three or more.
- **No ordering across topics.** Events with the same key stay ordered within a topic, but `application.created` and
  `application.updated` are different topics. The API only allows an update after the application exists, and a rare early
  `updated` is retried, then dead-lettered.
- **No replay tool for the dead-letter topic yet.** `make dlq` shows what is there; resending is manual.
- **`processed_events` expires after a week** (a TTL index). A duplicate after that is still harmless, because layer 1 holds.
- The job-index worker keeps `job_index` up to date, but the job search does not read it yet.
