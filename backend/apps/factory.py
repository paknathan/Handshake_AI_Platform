"""Builds a FastAPI app from a list of routers: the same middleware, error handler and /health for all."""
import logging
import time
from contextlib import asynccontextmanager
from typing import Callable

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from core.config import settings
from core.db import get_database, get_db, wait_ready
from core.exceptions import DomainError
from core.tracing import HEADER, configure_logging, current_trace_id, log_event, new_trace_id
from services import storage

# The gateway forwards /api/<path> unchanged; root_path makes every service accept both
# /jobs and /api/jobs, so the same app works behind the gateway and when called directly.
API_PREFIX = "/api"
log = logging.getLogger("http")


@asynccontextmanager
async def lifespan(app: FastAPI):
    wait_ready(get_database())  # waits for MongoDB if it is still starting, then creates the indexes (idempotent)
    yield


def create_app(name: str, routers: list[APIRouter], *, title: str | None = None, pictures: bool = False,
               health_extra: Callable[[], dict] | None = None) -> FastAPI:
    """Build one FastAPI app: the same CORS settings, error handler, /health and database start-up for every
    service; only `routers` (and whether it serves pictures) differ. `name` is what /health reports, so you can
    see which service answered; `health_extra` adds more to it (the assistant reports what it can reach).
    """
    configure_logging()
    app = FastAPI(title=title or f"Handshake — Pair 05 — {name}", lifespan=lifespan, root_path=API_PREFIX)

    @app.middleware("http")
    async def trace_requests(request: Request, call_next):
        """Tracing (Part 6): take the caller's X-Trace-Id (another service, forwarding the request it is handling) or
        start a new one; everything this request does (log lines, Kafka events, calls to other services) carries it."""
        trace_id = request.headers.get(HEADER) or new_trace_id()
        token = current_trace_id.set(trace_id)
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers[HEADER] = trace_id
            return response
        finally:
            if request.url.path not in ("/health", f"{API_PREFIX}/health"):
                log_event(log, "request", service=name, method=request.method, path=request.url.path, status=status,
                          ms=round((time.perf_counter() - started) * 1000, 1))
            current_trace_id.reset(token)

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

    for router in routers:
        app.include_router(router)

    if pictures:
        # Public profile pictures, read from GridFS. Resumes are NOT served here: they are only
        # streamed through an authenticated company endpoint. Not part of the documented API.
        @app.get("/uploads/profile_pictures/{filename}", include_in_schema=False)
        def get_picture(filename: str, db=Depends(get_db)):
            found = storage.read_picture(db, filename)
            if found is None:
                raise HTTPException(status_code=404, detail="Not Found")
            data, content_type = found
            return Response(data, media_type=content_type,
                            headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "public, max-age=3600"})

    @app.get("/health", tags=["health"])
    def health_check():
        return {"status": "ok", "pair": "05", "service": name, **(health_extra() if health_extra else {})}

    return app
