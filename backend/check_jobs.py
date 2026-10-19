# backend/check_jobs.py
from db import SessionLocal
from models import Job

with SessionLocal() as db:
    # Fetch the first 5 jobs from the database
    jobs = db.query(Job).limit(5).all()
    print("Valid Job IDs in your database:")
    for j in jobs:
        print(f"ID: {j.id} | Title: {j.title}")