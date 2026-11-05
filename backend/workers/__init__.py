"""
Kafka workers: small programs that consume events and do the writes behind the fast API replies.

    application-worker   application.created / application.updated   -> store the application, swap a resume
    notification-worker  application.status_changed                  -> tell the student
    event-worker         event.registration_created                  -> store the registration
    job-index-worker     job.created                                 -> add the job to the search index

Each is the same image started with a different WORKER setting (see registry.py and main.py). The handlers only
unpack the event and call a function in services/, where the business rules live.
"""
