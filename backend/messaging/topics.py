"""
The Kafka topics, named with the pair prefix (p05). One place, so a producer and its consumer can never
disagree about a name.

    topic                              producer                         consumer
    p05.application.created            application-svc  (apply)         application-worker
    p05.application.updated            application-svc  (new resume)    application-worker
    p05.application.status_changed     application-svc  (company)       notification-worker
    p05.event.registration_created     event-svc        (register)      event-worker
    p05.job.created                    job-svc          (company)       job-index-worker
    p05.dlq                            any worker       (messages that failed for good; read by hand)
"""

PREFIX = "p05"
PARTITIONS = 3  # per topic: lets up to three copies of a worker share the load


def topic(name: str) -> str:
    return f"{PREFIX}.{name}"


APPLICATION_CREATED = topic("application.created")
APPLICATION_UPDATED = topic("application.updated")
APPLICATION_STATUS_CHANGED = topic("application.status_changed")
EVENT_REGISTRATION_CREATED = topic("event.registration_created")
JOB_CREATED = topic("job.created")
DLQ = topic("dlq")  # dead-letter topic: where a message goes after its retries are used up

ALL = (APPLICATION_CREATED, APPLICATION_UPDATED, APPLICATION_STATUS_CHANGED, EVENT_REGISTRATION_CREATED, JOB_CREATED, DLQ)
