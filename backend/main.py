"""
FastAPI entry point that serves EVERY service in one process (Handshake Lab 2, Pair 05).

Tests and quick local development use this. In Docker and Kubernetes each service runs on its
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
from routers import (
    application_routes, assistant_routes, auth_routes, company_applicant_routes, company_event_routes,
    company_job_routes, company_routes, event_routes, job_routes, preferences_routes, student_registration_routes,
    student_routes,
)

app = create_app(
    "monolith",
    [
        auth_routes.router, student_routes.router, preferences_routes.router, student_registration_routes.router,
        job_routes.router, application_routes.router, event_routes.router,
        company_routes.router, company_job_routes.router, company_applicant_routes.router, company_event_routes.router,
        assistant_routes.router,
    ],
    title="Handshake Lab 2 — Pair 05 (all services)",
    pictures=True,
)
