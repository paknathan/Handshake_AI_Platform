"""`seed --reset` must clear everything the app writes, or restarted ids collide with what is left behind.

Found on AWS: the reset dropped the id counters but not `notifications`, so the next notification got an id that
already existed, MongoDB refused it, and the worker logged "already exists" and dropped it.
"""
from tools.seed_generator import COLLECTIONS

# Not cleared on purpose: fixed ids (R1, R2, ...) and it fills itself again when empty (assistant/memory.py).
KEPT_ON_RESET = {"assistant_rules"}


def test_a_reset_clears_every_collection_the_app_creates(db_session):
    # ensure_indexes (run at the start of the test session) creates a collection for every index the app declares.
    existing = {name for name in db_session.list_collection_names() if not name.startswith(("system.", "test_"))}
    left_behind = existing - set(COLLECTIONS) - KEPT_ON_RESET
    assert not left_behind, f"add these to COLLECTIONS in tools/seed_generator.py: {sorted(left_behind)}"


def test_the_collections_the_workers_and_the_assistant_write_are_cleared():
    for name in ("notifications", "processed_events", "job_index", "student_memory", "memory_consolidations"):
        assert name in COLLECTIONS
