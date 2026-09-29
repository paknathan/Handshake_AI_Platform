"""
Seed data generator for the Handshake platform (Pair 05).

Generates the minimum required volumes from the lab spec: 200 students,
50 companies, 300 jobs, 1500 applications, and 100 events, spread across
CITY_SET (San Jose, Santa Clara, Palo Alto), using SEED=5 for every
generator and random_state, per the lab's common requirements table.

Also generates 400 event registrations. That count is NOT in the lab's
required-volumes list -- it's an addition so the Registration table isn't
left empty. Remove gen_registrations() below if you'd rather leave event
sign-ups to be created through the real registration endpoint instead.

All seeded student/company accounts share one bcrypt-hashed test password
("Password123!") so you can log into any seeded account while testing.
Seeded resume_path values are placeholder strings, not real PDF files --
actual uploads get stored once the apply/upload endpoint exists.

Usage:
    docker compose up -d      # start MySQL
    cd backend
    python seed_generator.py  # creates tables (if needed) and seeds data
"""
import random
from datetime import timedelta, time as dtime

from faker import Faker
from passlib.hash import bcrypt

from db import SessionLocal, engine, Base
from models import (
    Student,
    Company,
    Job,
    JobCategory,
    Application,
    ApplicationStatus,
    Event,
    Registration,
)

SEED = 5
CITY_SET = ["San Jose", "Santa Clara", "Palo Alto"]
SEED_PASSWORD_HASH = bcrypt.hash("Password123!")

random.seed(SEED)
fake = Faker()
Faker.seed(SEED)

MAJORS = [
    "Computer Science",
    "Data Science",
    "Electrical Engineering",
    "Information Systems",
    "Business Analytics",
    "Mechanical Engineering",
]
DEGREES = ["BS", "MS"]
SKILLS_POOL = [
    "Python", "SQL", "React", "FastAPI", "Machine Learning", "Java",
    "AWS", "Docker", "Data Analysis", "Excel", "Tableau", "C++",
]


def gen_students(n=200):
    students = []
    for _ in range(n):
        students.append(Student(
            name=fake.name(),
            email=fake.unique.email(),
            hashed_password=SEED_PASSWORD_HASH,
            college_name=fake.company() + " University",
            date_of_birth=fake.date_of_birth(minimum_age=18, maximum_age=30),
            city=random.choice(CITY_SET),
            state="CA",
            country="USA",
            career_objective=fake.sentence(nb_words=12),
            degree=random.choice(DEGREES),
            major=random.choice(MAJORS),
            graduation_year=random.randint(2025, 2028),
            cgpa=round(random.uniform(2.8, 4.0), 2),
            experience=fake.paragraph(nb_sentences=2),
            skills=", ".join(random.sample(SKILLS_POOL, k=random.randint(3, 6))),
            profile_picture=None,
            phone=fake.msisdn()[:10],
        ))
    return students


def gen_companies(n=50):
    companies = []
    for _ in range(n):
        companies.append(Company(
            name=fake.company(),
            email=fake.unique.company_email(),
            hashed_password=SEED_PASSWORD_HASH,
            location=random.choice(CITY_SET),
            description=fake.catch_phrase(),
            contact_info=fake.phone_number(),
            profile_picture=None,
        ))
    return companies


def gen_jobs(companies, n=300):
    jobs = []
    categories = list(JobCategory)
    for _ in range(n):
        posting = fake.date_between(start_date="-60d", end_date="today")
        jobs.append(Job(
            company=random.choice(companies),
            title=fake.job(),
            posting_date=posting,
            deadline=posting + timedelta(days=random.randint(14, 60)),
            location=random.choice(CITY_SET),
            salary=random.randint(45000, 165000),
            description=fake.paragraph(nb_sentences=4),
            category=random.choice(categories),
        ))
    return jobs


def gen_applications(students, jobs, n=1500):
    applications = []
    statuses = list(ApplicationStatus)
    for i in range(n):
        applications.append(Application(
            student=random.choice(students),
            job=random.choice(jobs),
            resume_path=f"resumes/seed_resume_{i % 200}.pdf",
            status=random.choice(statuses),
        ))
    return applications


def gen_events(companies, n=100):
    events = []
    for _ in range(n):
        events.append(Event(
            company=random.choice(companies),
            name=fake.catch_phrase() + " Info Session",
            description=fake.paragraph(nb_sentences=3),
            date=fake.date_between(start_date="today", end_date="+90d"),
            time=dtime(hour=random.randint(9, 17), minute=random.choice([0, 15, 30, 45])),
            location=random.choice(CITY_SET),
            eligibility=random.choice(MAJORS + ["All majors"]),
        ))
    return events


def gen_registrations(students, events, n=400):
    """Extra, not in the lab's required-volumes list -- see module docstring."""
    regs = []
    seen = set()
    attempts = 0
    while len(regs) < n and attempts < n * 5:
        attempts += 1
        s = random.choice(students)
        e = random.choice(events)
        key = (id(s), id(e))
        if key in seen:
            continue
        seen.add(key)
        regs.append(Registration(student=s, event=e))
    return regs


def run():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        print("Generating students...")
        students = gen_students(200)
        db.add_all(students)
        db.flush()

        print("Generating companies...")
        companies = gen_companies(50)
        db.add_all(companies)
        db.flush()

        print("Generating jobs...")
        jobs = gen_jobs(companies, 300)
        db.add_all(jobs)
        db.flush()

        print("Generating applications...")
        applications = gen_applications(students, jobs, 1500)
        db.add_all(applications)

        print("Generating events...")
        events = gen_events(companies, 100)
        db.add_all(events)
        db.flush()

        print("Generating event registrations (extra, not required by spec)...")
        registrations = gen_registrations(students, events, 400)
        db.add_all(registrations)

        db.commit()
        print(
            f"Seeded: {len(students)} students, {len(companies)} companies, "
            f"{len(jobs)} jobs, {len(applications)} applications, "
            f"{len(events)} events, {len(registrations)} registrations."
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run()
