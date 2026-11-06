"""
Application settings, read once from the environment (a `.env` file is loaded
with python-dotenv; real environment variables win over the file).

Everything that can differ between machines or between "dev" and "test" lives
here, so no other module reads os.environ directly.
"""
import os
from dataclasses import dataclass
from urllib.parse import quote_plus

from dotenv import load_dotenv

load_dotenv()


def _default_mongo_uri() -> str:
    user = quote_plus(os.getenv("MONGO_USER", "handshake"))
    password = quote_plus(os.getenv("MONGO_PASSWORD", "changeme"))
    host = os.getenv("MONGO_HOST", "127.0.0.1")
    port = os.getenv("MONGO_PORT", "9052")
    return f"mongodb://{user}:{password}@{host}:{port}/?authSource=admin"


@dataclass(frozen=True)
class Settings:
    """Every setting the app needs, read once at start-up. Frozen, so nothing changes it while running."""
    mongo_uri: str
    mongo_db_name: str
    kafka_bootstrap_servers: str  # empty = no broker: events are handled in-process (tests, quick local runs)
    student_service_url: str  # the assistant calls the platform over HTTP when all three of these are set
    job_service_url: str
    event_service_url: str
    platform_timeout_seconds: float
    worker_name: str  # which worker this process runs (workers/registry.py), set by the container
    worker_demo_pause_seconds: float  # failure demo only: a worker waits this long after its database write
    session_ttl_seconds: int
    session_cookie_name: str
    cookie_secure: bool
    cors_origins: tuple[str, ...]
    max_picture_bytes: int = 2 * 1024 * 1024
    max_resume_bytes: int = 10 * 1024 * 1024

    @classmethod
    def from_env(cls) -> "Settings":
        """Read the settings from the environment (a .env file fills in anything not already set)."""
        origins = os.getenv("CORS_ORIGINS", "http://localhost:9051")
        return cls(
            # 127.0.0.1, not "localhost": on macOS "localhost" can resolve to IPv6 first and hang.
            # MONGO_URI wins; otherwise it is built from the pieces (the .env.example values).
            mongo_uri=os.getenv("MONGO_URI") or _default_mongo_uri(),
            mongo_db_name=os.getenv("MONGO_DB", "p05_handshake"),
            kafka_bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", ""),
            student_service_url=os.getenv("STUDENT_SERVICE_URL", ""),
            job_service_url=os.getenv("JOB_SERVICE_URL", ""),
            event_service_url=os.getenv("EVENT_SERVICE_URL", ""),
            platform_timeout_seconds=float(os.getenv("PLATFORM_TIMEOUT_SECONDS", "10")),
            worker_name=os.getenv("WORKER", ""),
            worker_demo_pause_seconds=float(os.getenv("WORKER_DEMO_PAUSE_SECONDS", "0")),
            # Sessions live in MongoDB (opaque random token in an HttpOnly cookie), so there is no signing secret.
            session_ttl_seconds=int(os.getenv("SESSION_TTL_SECONDS", str(8 * 3600))),
            session_cookie_name=os.getenv("SESSION_COOKIE_NAME", "p05_session"),
            cookie_secure=os.getenv("SESSION_COOKIE_SECURE", "").lower() in ("1", "true", "yes"),  # set once served over HTTPS
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
        )


settings = Settings.from_env()
