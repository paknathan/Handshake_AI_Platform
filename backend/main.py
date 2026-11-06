"""
FastAPI entry point that serves EVERY service in one process (Handshake Lab 2, Pair 05).

Tests and quick local development use this (the workers' handlers run in-process, see messaging/bus.py). In Docker and Kubernetes each service runs on its
own from apps/ (apps.student, apps.company, apps.job, apps.application, apps.event,
apps.assistant); the app factory and the rules are shared (see apps/__init__.py).

Layout (each layer only talks to the one below it):

    routers/    HTTP only: parse the request, call a service, shape the response
    services/   business rules and database queries (no FastAPI imports)
    models/     MongoDB document types     schemas/   Pydantic request/response models
    config.py   settings from the environment   db.py   MongoDB client, ids, indexes
    exceptions.py   domain errors the services raise; turned into HTTP responses by apps/factory.py
"""
from apps.factory import create_app
from messaging.bus import get_bus
from routers import (
    application_routes, assistant_routes, auth_routes, company_applicant_routes, company_event_routes,
    company_job_routes, company_routes, event_routes, job_routes, notification_routes, preferences_routes,
    student_registration_routes, student_routes,
)
from workers.registry import register_inline

app = create_app(
    "monolith",
    [
        auth_routes.router, student_routes.router, preferences_routes.router, student_registration_routes.router,
        notification_routes.router, job_routes.router, application_routes.router, event_routes.router,
        company_routes.router, company_job_routes.router, company_applicant_routes.router, company_event_routes.router,
        assistant_routes.router,
    ],
    title="Handshake Lab 2 — Pair 05 (all services)",
    pictures=True,
)

# No Kafka configured (tests, `uvicorn main:app`): run the workers' handlers in this process, right when an event is
# published. With KAFKA_BOOTSTRAP_SERVERS set this does nothing, because the worker containers do the job instead.
register_inline(get_bus())
