"""
FastAPI entry point for the Handshake Lab 1 backend (Pair 05).

Layout (each layer only talks to the one below it):

    routers/    HTTP only: parse the request, call a service, shape the response
    services/   business rules and database queries (no FastAPI imports)
    models/     SQLAlchemy tables           schemas/   Pydantic request/response models
    config.py   settings from the environment   db.py   engine / session / Base
    exceptions.py   domain errors the services raise; turned into HTTP responses below
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from config import settings
from exceptions import DomainError
from routers import (
    assistant_routes, auth_routes, company_routes, event_routes, job_routes, preferences_routes, student_routes,
)


def create_app() -> FastAPI:
    app = FastAPI(title="Handshake Lab 1 — Pair 05")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),  # the frontend dev server
        allow_credentials=True,  # required so the session cookie is sent/received
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret_key,
        same_site="lax",
        https_only=False,  # set True once served over HTTPS
    )

    @app.exception_handler(DomainError)
    async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
        # One place that turns a service-layer error into an HTTP response,
        # in the same {"detail": ...} shape FastAPI uses for its own errors.
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    for module in (
        auth_routes, student_routes, preferences_routes, job_routes, event_routes, company_routes, assistant_routes,
    ):
        app.include_router(module.router)

    # Serve ONLY the profile_pictures folder. Never mount the parent uploads/
    # folder: that would make every uploaded resume downloadable by URL.
    settings.picture_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads/profile_pictures", StaticFiles(directory=settings.picture_dir), name="profile_pictures")

    @app.get("/health", tags=["health"])
    def health_check():
        return {"status": "ok", "pair": "05"}

    return app


app = create_app()
