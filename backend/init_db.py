"""
Creates all tables from the SQLAlchemy models.

Run this once before using the app (or rely on seed_generator.py, which
calls this itself before inserting data).

Usage: python init_db.py
Requires MySQL to be up: docker compose up -d
"""
from db import Base, engine
import models  # noqa: F401  (import registers model classes with Base)

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    print("Tables created.")
