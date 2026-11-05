"""
Shared test setup.

Tests run the real FastAPI app in-process (Starlette's TestClient) against a
separate MongoDB database, `p05_handshake_test`, so the development data is never
touched. The database is dropped and its indexes re-created at the start of every
test run, and dropped again at the end.

The DB name is forced BEFORE the app is imported, because config.py reads the
environment when it is first imported.
"""
import os

os.environ["MONGO_DB"] = "p05_handshake_test"

import pytest
from fastapi.testclient import TestClient

TEST_DB = "p05_handshake_test"


@pytest.fixture(scope="session", autouse=True)
def database():
    from core.db import client, ensure_indexes, get_database

    db = get_database()
    # Never reset anything that isn't the dedicated test database.
    assert db.name == TEST_DB, f"refusing to reset database {db.name!r}"
    try:
        client.drop_database(TEST_DB)
        ensure_indexes(db)
    except Exception as exc:  # most likely: MongoDB isn't running
        pytest.exit(
            f"Could not reach MongoDB ({type(exc).__name__}). Start it with:\n  docker compose up -d mongo",
            returncode=2,
        )
    yield
    client.drop_database(TEST_DB)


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
    """The test database, for tests that need to look at (or plant) stored documents."""
    from core.db import get_database
    return get_database()
