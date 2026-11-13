"""
How the assistant reaches the rest of the platform (jobs, events, preferences, saving, registering).

The tools in tools.py never touch the database or the other services themselves; they ask a `Platform`. There are two:

  HttpPlatform    Calls the other services over HTTP (job-svc, event-svc, student-svc). Used when STUDENT_SERVICE_URL,
                  JOB_SERVICE_URL and EVENT_SERVICE_URL are set, i.e. in Docker Compose and Kubernetes. It forwards the
                  student's own login cookie, so every service checks for itself who is asking and what they may do:
                  the assistant cannot read or change anything the student could not.
  DirectPlatform  Calls the same service functions in-process. Used by the tests and the all-in-one app (main.py), where
                  there are no other services to call.

Both return exactly the same plain data (the JSON the REST API returns), so a tool behaves the same either way.
tests/test_platform.py checks that, call by call.
"""
import contextvars
import logging
from datetime import date
from typing import Any, Protocol

import httpx

from core import db as store
from core.config import settings
from core.db import get_database
from core.exceptions import AuthenticationError, BadRequestError, NotFoundError, ServiceUnavailableError
from core.tracing import HEADER, get_trace_id
from models import Student
from schemas import EventOut, JobDetailOut, JobOut, PreferencesOut, RegistrationOut, SavedJobOut
from services import event_service, job_service, preferences_service, saved_service

log = logging.getLogger("assistant.platform")

# The logged-in student's session token for the request being answered (set by services/assistant_service.py).
session_token: contextvars.ContextVar[str | None] = contextvars.ContextVar("session_token", default=None)


class Platform(Protocol):
    def preferences(self, student_id: int) -> dict: ...
    def search_jobs(self, **filters: Any) -> list[dict]: ...
    def job_details(self, job_id: int) -> dict | None: ...
    def search_events(self, **filters: Any) -> list[dict]: ...
    def save_job(self, student_id: int, job_id: int) -> dict: ...
    def register_event(self, student_id: int, event_id: int) -> dict: ...
    def health(self) -> dict: ...


def _json(model) -> dict:
    """A response model as the plain JSON-style dict the REST API sends (dates and decimals as text)."""
    return model.model_dump(mode="json")


class DirectPlatform:
    """The same service functions the REST routes call, run in this process."""

    def preferences(self, student_id: int) -> dict:
        return _json(PreferencesOut(**preferences_service.load_preferences(get_database(), student_id)))

    def search_jobs(self, **filters: Any) -> list[dict]:
        return [_json(JobOut.from_job(j)) for j in job_service.search_jobs(get_database(), **filters)]

    def job_details(self, job_id: int) -> dict | None:
        try:
            return _json(JobDetailOut.from_job(job_service.get_job(get_database(), job_id)))
        except NotFoundError:
            return None

    def search_events(self, **filters: Any) -> list[dict]:
        return [_json(EventOut.from_event(e)) for e in event_service.list_upcoming_events(get_database(), **filters)]

    def save_job(self, student_id: int, job_id: int) -> dict:
        return _json(SavedJobOut.from_job(saved_service.save_job(get_database(), student_id, job_id)))

    def register_event(self, student_id: int, event_id: int) -> dict:
        db = get_database()
        student = store.get(db, Student, student_id)
        if student is None:
            raise NotFoundError("Student not found")
        return _json(RegistrationOut.from_registration(event_service.register_for_event(db, student, event_id)))

    def health(self) -> dict:
        return {"mode": "direct"}


class HttpPlatform:
    """Calls the other services over HTTP, as the student."""

    def __init__(self, urls: dict[str, str], client: httpx.Client | None = None):
        self.urls = {name: url.rstrip("/") for name, url in urls.items()}
        self.client = client or httpx.Client(timeout=settings.platform_timeout_seconds)

    def _call(self, service: str, method: str, path: str, **kwargs):
        token = session_token.get()
        headers = {"Cookie": f"{settings.session_cookie_name}={token}"} if token else {}
        if get_trace_id():
            headers[HEADER] = get_trace_id()  # the downstream service logs (and publishes events) under the same trace
        try:
            response = self.client.request(method, f"{self.urls[service]}{path}", headers=headers, **kwargs)
        except httpx.HTTPError as exc:  # connection refused, timeout, ...
            log.error("the %s service did not answer %s %s: %s", service, method, path, exc)
            raise ServiceUnavailableError(f"The {service} service did not answer ({type(exc).__name__}).") from exc
        if response.status_code >= 500:
            log.error("the %s service failed on %s %s: HTTP %s", service, method, path, response.status_code)
            raise ServiceUnavailableError(f"The {service} service had a problem (HTTP {response.status_code}).")
        if response.status_code >= 400:
            try:
                detail = response.json().get("detail")
            except ValueError:
                detail = None
            message = detail if isinstance(detail, str) else f"The {service} service refused the request."
            raise {401: AuthenticationError, 404: NotFoundError}.get(response.status_code, BadRequestError)(message)
        return response.json()

    @staticmethod
    def _params(filters: dict) -> dict:
        """Only the filters that are set, as query-string text."""
        out = {}
        for name, value in filters.items():
            if value is None or value is False:
                continue
            out[name] = "true" if value is True else value.isoformat() if isinstance(value, date) else str(value)
        return out

    def preferences(self, student_id: int) -> dict:  # who is asking comes from the login session, not from student_id
        return self._call("student", "GET", "/students/me/preferences")

    def search_jobs(self, **filters: Any) -> list[dict]:
        return self._call("job", "GET", "/jobs", params=self._params(filters))

    def job_details(self, job_id: int) -> dict | None:
        try:
            return self._call("job", "GET", f"/jobs/{job_id}")
        except NotFoundError:
            return None

    def search_events(self, **filters: Any) -> list[dict]:
        return self._call("event", "GET", "/events", params=self._params(filters))

    def save_job(self, student_id: int, job_id: int) -> dict:
        return self._call("job", "POST", f"/jobs/{job_id}/save")

    def register_event(self, student_id: int, event_id: int) -> dict:
        return self._call("event", "POST", f"/events/{event_id}/register")

    def health(self) -> dict:
        """Can the assistant reach each service it depends on? (shown on the assistant service's /health)"""
        status = {"mode": "http"}
        for name, url in self.urls.items():
            try:
                response = self.client.get(f"{url}/health", timeout=2)
                status[name] = "ok" if response.status_code == 200 else f"HTTP {response.status_code}"
            except httpx.HTTPError as exc:
                status[name] = f"unreachable ({type(exc).__name__})"
        return status


_platform: Platform | None = None


def get_platform() -> Platform:
    """HTTP when all three service URLs are configured, otherwise direct."""
    global _platform
    if _platform is None:
        urls = {"student": settings.student_service_url, "job": settings.job_service_url, "event": settings.event_service_url}
        _platform = HttpPlatform(urls) if all(urls.values()) else DirectPlatform()
    return _platform


def use_platform(platform: Platform | None) -> None:
    """Replace the platform (tests); None goes back to choosing from the settings."""
    global _platform
    _platform = platform


def use_session(token: str | None):
    """Set the logged-in student's session token for the current request. Returns a token for reset_session()."""
    return session_token.set(token)


def reset_session(token) -> None:
    session_token.reset(token)
