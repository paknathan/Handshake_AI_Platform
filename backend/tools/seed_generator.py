"""
Seed data generator for the Handshake platform (Pair 05), writing to MongoDB.

Generates the minimum required volumes from the lab spec: 200 students,
50 companies, 300 jobs, 1500 applications, and 100 events, spread across
CITY_SET (San Jose, Santa Clara, Palo Alto), using SEED=5 for every
generator and random_state, per the lab's common requirements table.

Also generates 400 event registrations. That count is NOT in the lab's
required-volumes list -- it's an addition so the registrations collection isn't
left empty.

`--scale load` generates a bigger data set for the JMeter tests (1,000 students,
100 companies, 2,000 jobs, 10,000 applications, 300 events, 2,000 registrations),
still with SEED=5.

All seeded student/company accounts share one bcrypt-hashed test password
("Password123!") so you can log into any seeded account while testing.
Seeded resume_path values are placeholder strings, not real PDF files --
actual uploads get stored once the apply/upload endpoint exists.

Usage:
    docker compose up -d mongo           # start MongoDB
    cd backend
    python -m tools.seed_generator             # seed the base data (refuses if data exists)
    python -m tools.seed_generator --reset     # drop the seeded collections first
    python -m tools.seed_generator --scale load --reset
"""
import argparse
import random
from datetime import timedelta, time as dtime

from faker import Faker
from passlib.hash import bcrypt

from core.db import ensure_indexes, get_database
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

SCALES = {
    # students, companies, jobs, applications, events, registrations
    "base": dict(students=200, companies=50, jobs=300, applications=1500, events=100, registrations=400),
    "load": dict(students=1000, companies=100, jobs=2000, applications=10000, events=300, registrations=2000),
}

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
    for i in range(1, n + 1):
        students.append(Student(
            id=i,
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
    for i in range(1, n + 1):
        companies.append(Company(
            id=i,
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
    for i in range(1, n + 1):
        posting = fake.date_between(start_date="-60d", end_date="today")
        jobs.append(Job(
            id=i,
            company_id=random.choice(companies).id,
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
    """One application per (student, job) pair -- the database enforces it with a unique index."""
    applications = []
    statuses = list(ApplicationStatus)
    seen = set()
    attempts = 0
    while len(applications) < n and attempts < n * 20:
        attempts += 1
        student, job = random.choice(students), random.choice(jobs)
        if (student.id, job.id) in seen:
            continue
        seen.add((student.id, job.id))
        i = len(applications)
        applications.append(Application(
            id=i + 1,
            student_id=student.id,
            job_id=job.id,
            resume_path=f"resumes/seed_resume_{i % 200}.pdf",
            status=random.choice(statuses),
        ))
    return applications


def gen_events(companies, n=100):
    events = []
    for i in range(1, n + 1):
        events.append(Event(
            id=i,
            company_id=random.choice(companies).id,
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
        if (s.id, e.id) in seen:
            continue
        seen.add((s.id, e.id))
        regs.append(Registration(id=len(regs) + 1, student_id=s.id, event_id=e.id))
    return regs


def _save(db, cls, rows):
    """Insert with the ids already assigned, and move the id counter past them."""
    if rows:
        db[cls.collection].insert_many([r.to_mongo() for r in rows])
    db.counters.replace_one({"_id": cls.collection}, {"_id": cls.collection, "seq": len(rows)}, upsert=True)


# Everything the app stores. A reset drops all of it together: the id counters restart, so anything
# left behind (preferences, sessions, files, ...) would collide with, or point at, the new records.
COLLECTIONS = [
    "students", "companies", "jobs", "applications", "events", "registrations", "counters",
    "student_preferences", "saved_jobs", "sessions", "conversations",
    "resumes.files", "resumes.chunks", "pictures.files", "pictures.chunks",
    # Written by the Kafka workers and the assistant. Left behind after a reset they collide with the restarted ids
    # (a new notification got an id that already existed and was silently dropped) or point at the wrong student.
    # `assistant_rules` is not listed: it holds fixed ids (R1, R2, ...) and fills itself again when it is empty.
    "notifications", "processed_events", "job_index", "student_memory", "memory_consolidations",
    "compactions", "traces",
]


def run(scale: str = "base", reset: bool = False):
    """Create the seed data in MongoDB: (optionally drop everything first), generate every collection in memory,
    then insert it and move each id counter past the ids used. Nothing is inserted until all of it has been generated.
    """
    counts = SCALES[scale]
    db = get_database()
    if reset:
        for name in COLLECTIONS:
            db[name].drop()
    elif db.students.count_documents({}, limit=1):
        raise SystemExit("The database already has students. Re-run with --reset to replace the seed data.")
    ensure_indexes(db)

    print("Generating students...")
    students = gen_students(counts["students"])
    print("Generating companies...")
    companies = gen_companies(counts["companies"])
    print("Generating jobs...")
    jobs = gen_jobs(companies, counts["jobs"])
    print("Generating applications...")
    applications = gen_applications(students, jobs, counts["applications"])
    print("Generating events...")
    events = gen_events(companies, counts["events"])
    print("Generating event registrations (extra, not required by spec)...")
    registrations = gen_registrations(students, events, counts["registrations"])

    for cls, rows in [(Student, students), (Company, companies), (Job, jobs), (Application, applications),
                      (Event, events), (Registration, registrations)]:
        _save(db, cls, rows)
    print(
        f"Seeded ({scale}): {len(students)} students, {len(companies)} companies, "
        f"{len(jobs)} jobs, {len(applications)} applications, "
        f"{len(events)} events, {len(registrations)} registrations. SEED={SEED}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--scale", choices=sorted(SCALES), default="base")
    parser.add_argument("--reset", action="store_true", help="drop the seeded collections first")
    args = parser.parse_args()
    run(args.scale, args.reset)
