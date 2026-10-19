"""
Shared test setup.

Tests run the real FastAPI app in-process (Starlette's TestClient) against a
separate MySQL database, `p05_handshake_test`, so the development data is never
touched. The database is created once (see README / docs) and its tables are
dropped and re-created at the start of every test run.

The DB name is forced BEFORE the app is imported, because db.py reads the
environment when it is first imported.
"""
import os
import pathlib
import shutil
import tempfile

_UPLOADS = tempfile.mkdtemp(prefix="handshake-test-uploads-")
os.environ["DB_NAME"] = "p05_handshake_test"
os.environ["UPLOAD_DIR"] = _UPLOADS  # uploaded files never touch the real uploads/ folder
os.environ.setdefault("SESSION_SECRET_KEY", "test-only-secret")

import pytest
from fastapi.testclient import TestClient

TEST_DB = "p05_handshake_test"


@pytest.fixture(scope="session", autouse=True)
def database():
    from db import Base, engine
    import models  # noqa: F401  (registers every table with Base)

    # Never reset anything that isn't the dedicated test database.
    assert engine.url.database == TEST_DB, f"refusing to reset database {engine.url.database!r}"
    try:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    except Exception as exc:  # most likely: the test database doesn't exist yet
        pytest.exit(
            f"Could not reach the test database '{TEST_DB}' ({type(exc).__name__}). Create it once with:\n"
            "  docker exec p05_mysql mysql -uroot -pchangeme -e \"CREATE DATABASE IF NOT EXISTS p05_handshake_test; "
            "GRANT ALL PRIVILEGES ON p05_handshake_test.* TO 'handshake'@'%'; FLUSH PRIVILEGES;\"",
            returncode=2,
        )
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture(scope="session", autouse=True)
def clean_uploads():
    """Uploads go to a temp folder (see UPLOAD_DIR above); remove it when the run ends."""
    yield
    shutil.rmtree(_UPLOADS, ignore_errors=True)


@pytest.fixture(scope="session")
def app():
    from main import app as fastapi_app
    return fastapi_app


@pytest.fixture
def make_client(app):
    """Factory for independent clients (each has its own cookie jar = its own login)."""
    clients = []

    def _make():
        c = TestClient(app)
        clients.append(c)
        return c

    yield _make
    for c in clients:
        c.close()


@pytest.fixture
def anon(make_client):
    return make_client()


@pytest.fixture
def db_session():
    from db import SessionLocal
    session = SessionLocal()
    yield session
    session.close()
