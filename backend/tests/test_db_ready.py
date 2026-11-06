"""wait_ready: a service or worker waits for MongoDB to come up instead of crashing (Kubernetes starts every pod at once)."""
import pymongo.errors
import pytest

from core import db as store


class FlakyClient:
    """Stands in for the MongoDB client: the first `failures` pings fail, as if the database were still starting."""

    def __init__(self, failures):
        self.pings, self.failures = 0, failures
        self.admin = self

    def command(self, name):
        self.pings += 1
        if self.pings <= self.failures:
            raise pymongo.errors.ServerSelectionTimeoutError("not up yet")
        return {"ok": 1}


def test_it_waits_until_mongodb_answers_then_creates_the_indexes(monkeypatch, db_session):
    flaky = FlakyClient(failures=3)
    monkeypatch.setattr(store, "client", flaky)
    store.wait_ready(db_session, timeout=5, pause=0)
    assert flaky.pings == 4                                     # three failures, then success
    assert "email_1" in db_session.students.index_information()  # and the indexes were made


def test_it_gives_up_after_the_timeout_so_a_database_that_is_really_down_is_reported(monkeypatch, db_session):
    monkeypatch.setattr(store, "client", FlakyClient(failures=10**6))
    with pytest.raises(pymongo.errors.ServerSelectionTimeoutError):
        store.wait_ready(db_session, timeout=0.05, pause=0.01)
