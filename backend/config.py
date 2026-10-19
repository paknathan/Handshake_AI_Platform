"""
Application settings, read once from the environment (a `.env` file is loaded
with python-dotenv; real environment variables win over the file).

Everything that can differ between machines or between "dev" and "test" lives
here, so no other module reads os.environ directly.
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    session_secret_key: str
    cors_origins: tuple[str, ...]
    upload_dir: Path
    max_picture_bytes: int = 2 * 1024 * 1024
    max_resume_bytes: int = 10 * 1024 * 1024

    @property
    def database_url(self) -> URL:
        # URL.create() escapes special characters in the password for us.
        return URL.create(
            "mysql+pymysql",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )

    @property
    def picture_dir(self) -> Path:
        # Served publicly as static files. Resumes must never live here.
        return self.upload_dir / "profile_pictures"

    @property
    def resume_dir(self) -> Path:
        # Private: only streamed through an authenticated endpoint.
        return self.upload_dir / "resumes"

    @classmethod
    def from_env(cls) -> "Settings":
        origins = os.getenv("CORS_ORIGINS", "http://localhost:9051")
        return cls(
            # 127.0.0.1, not "localhost": on macOS "localhost" can resolve to IPv6 first and hang.
            db_host=os.getenv("DB_HOST", "127.0.0.1"),
            db_port=int(os.getenv("DB_PORT", "9052")),
            db_user=os.getenv("DB_USER", "handshake"),
            db_password=os.getenv("DB_PASSWORD", "changeme"),
            db_name=os.getenv("DB_NAME", "p05_handshake"),
            session_secret_key=os.getenv("SESSION_SECRET_KEY", "dev-only-change-me"),
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
            upload_dir=Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads"))),
        )


settings = Settings.from_env()
