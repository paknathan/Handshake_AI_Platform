"""
Creates the MongoDB indexes (unique emails, one application per student and job,
session expiry, ...). Collections themselves are created on first write.

Run once before using the app (seed_generator.py also calls it).

Usage (from backend/): python -m tools.init_db
Requires MongoDB to be up: docker compose up -d mongo
"""
from core.db import ensure_indexes, get_database

if __name__ == "__main__":
    ensure_indexes(get_database())
    print("Indexes created.")
