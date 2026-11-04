"""
FastAPI entry point for the Handshake Lab 2 backend (Pair 05).

Layout (each layer only talks to the one below it):

    routers/    HTTP only: parse the request, call a service, shape the response
    services/   business rules and database queries (no FastAPI imports)
    models/     MongoDB document types           schemas/   Pydantic request/response models
    config.py   settings from the environment   db.py   engine / session / Base
    exceptions.py   domain errors the services raise; turned into HTTP responses below
"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from config import settings
from db import ensure_indexes, get_database, get_db
from exceptions import DomainError
from services import storage
from routers import (
    assistant_routes, auth_routes, company_routes, event_routes, job_routes, preferences_routes, student_routes,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_indexes(get_database())  # idempotent; makes a fresh database ready on first start
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Handshake Lab 2 — Pair 05", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),  # the frontend dev server
        allow_credentials=True,  # required so the session cookie is sent/received
        allow_methods=["*"],
        allow_headers=["*"],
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

    # Public profile pictures, read from GridFS. Resumes are NOT served here: they are only
    # streamed through an authenticated company endpoint. This is a mounted sub-application,
    # so it is not part of the documented API (and not in the OpenAPI contract).
    pictures = FastAPI()

    @pictures.get("/{filename}")
    def get_picture(filename: str, db=Depends(get_db)):
        found = storage.read_picture(db, filename)
        if found is None:
            raise HTTPException(status_code=404, detail="Not Found")
        data, content_type = found
        return Response(data, media_type=content_type,
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "public, max-age=3600"})

    app.mount("/uploads/profile_pictures", pictures, name="profile_pictures")

    @app.get("/health", tags=["health"])
    def health_check():
        return {"status": "ok", "pair": "05"}

    return app


app = create_app()
