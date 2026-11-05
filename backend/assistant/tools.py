"""The tools the language model may call. The agent loop (agent.py) validates every call against the schema
below, injects `student_id` itself (the model can never choose whose data to read) and gates `save_job_or_event`
behind the student's confirmation. Every tool returns a plain string and never raises.
"""
# assistant_tools.py
from datetime import date
from decimal import Decimal

from bson.decimal128 import Decimal128

from core import db as store
from core.db import contains, day, get_database
from core.exceptions import DomainError
from models import Job, Event, Student
from models.job import JobCategory
from services import event_service, preferences_service, saved_service
from services.loaders import attach_companies

SEARCH_JOBS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_jobs",
        "description": "Filter jobs by title, company, category, city, salary, skills, and deadline.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Keyword in the job title, e.g. 'data' or 'engineer'. Do not put job categories like 'internship' here."
                },
                "company": {
                    "type": "string",
                    "description": "Company name."
                },
                "category": {
                    "type": "string",
                    "description": "Job category or field: full_time, part_time, on_campus, internship. "
                    "Note that internship is a category, not a title keyword."
                },
                "city": {
                    "type": "string",
                    "description": "City where the job is located (derived from student preferences). The "
                    "three valid cities are San Jose, Palo Alto, and Santa Clara. Jobs are not marked remote."
                },
                "min_salary": {
                    "type": "number",
                    "description": "Minimum salary requirement."
                },
                "skills": {
                    "type": "string",
                    "description": "Short single-word keywords, comma-separated, e.g. 'data' or 'python'. Matched against title and description."
                },
                "deadline_before": {
                    "type": "string",
                    "description": "Application deadline filter. Jobs due on or before this date."
                },
                "remote": {"type": "boolean", "description": "True to return only remote jobs."}
            },
            "required": []
        }
    }
}

GET_STUDENT_PREFERENCES_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_student_preferences",
        "description": (
            "Return the current student's saved preferences: job categories, cities, "
            "keywords, minimum salary, whether remote is OK, and event preferences. "
            "Call this FIRST whenever the student says 'my city', 'near me', or refers "
            "to their saved preferences, and use the result to fill in search filters. "
            "If none are saved, tell the student and ask what they want. Takes no arguments."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    }
}

GET_JOB_DETAILS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_job_details",
        "description": "Get full details for ONE job. Use this when the student asks about a specific job, with the job_id from a search_jobs result.",
        "parameters": {
            "type": "object",
            "properties": {
                "job_id": {
                    "type": "integer",
                    "description": "The job's numeric ID exactly as returned by search_jobs (e.g. 168)."
                }
            },
            "required": ["job_id"]
        }
    }
}

SEARCH_EVENTS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_events",
        "description": (
            "Find upcoming events (career fairs, info sessions, etc.). Use this when the "
            "student asks about events. Only returns events happening today or later, "
            "at most 10, soonest first. To filter by a time period such as 'next month', "
            "compute date_from and date_to from today's date. Do not use this for jobs."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Keyword in the event name."},
                "city": {"type": "string", "description": "Only set this if the student names a city. City of the event: San Jose, Santa Clara, or Palo Alto."},
                "date_from": {"type": "string", "description": "Earliest event date, YYYY-MM-DD."},
                "date_to": {"type": "string", "description": "Latest event date, YYYY-MM-DD."},
                "major": {"type": "string", "description": "Student's major, e.g. 'Computer Science'. Also returns events open to all majors."}
            },
            "required": []
        }
    }
}

SAVE_JOB_OR_EVENT_SCHEMA = {
    "type": "function",
    "function": {
        "name": "save_job_or_event",
        "description": "Save a job, or register the student for an event. CHANGES STATE: the student is asked to confirm first. Use only when the student explicitly asks to save a job or sign up for an event; take the id from a previous search result. Do not retry if the student declines.",
        "parameters": {
            "type": "object",
            "properties": {
                "item_type": {
                    "type": "string",
                    "description": "The type of item to save: either 'job' or 'event'."
                },
                "item_id": {
                    "type": "integer",
                    "description": "The numeric ID of the job or event."
                }
            },
            "required": ["item_type", "item_id"]
        }
    }
}

def get_student_preferences(student_id):
    """Return the current student's saved job and event preferences as a string."""
    try:
        prefs = preferences_service.load_preferences(get_database(), student_id)

        if not prefs.get("has_preferences"):
            return "No preferences are saved for this student yet. Proceed by asking the student for their preferred city, job category, or skills."

        lines = []
        for key, value in prefs.items():
            if key in ("has_preferences", "updated_at"):
                continue
            if value is None or value == [] or value == "":
                continue                      
            if isinstance(value, (list, tuple)):
                value = ", ".join(str(v) for v in value)
            lines.append(f"{key.replace('_', ' ')}: {value}")

        return "Saved preferences: " + "; ".join(lines)
    except Exception:
        return "Unable to load student preferences at this moment. Please ask the student directly for their search criteria."


def search_jobs(student_id, title=None, company=None, category=None, city=None,
                min_salary=None, skills=None, deadline_before=None, remote=None):
    """Find open jobs. Builds a list of MongoDB conditions from whichever filters the model supplied (all optional)
    and ANDs them: jobs whose deadline has passed are always left out (jobs with no deadline stay in); then
    title, company, category, city, minimum salary, skills (matched in title or description) and a latest
    deadline. Returns at most 10, soonest deadline first.
    """
    try:
        db = get_database()
        today = date.today()
        conditions = [{"$or": [{"deadline": None}, {"deadline": {"$gte": day(today)}}]}]

        if remote:
            conditions.append({"location": contains("remote")})
        if title:
            conditions.append({"title": contains(title)})
        if company:
            company_ids = [raw["_id"] for raw in db.companies.find({"name": contains(company)}, {"_id": 1})]
            conditions.append({"company_id": {"$in": company_ids}})
        if category:
            key = category.strip().lower().replace("-", "_").replace(" ", "_")
            try:
                conditions.append({"category": JobCategory(key).value})
            except ValueError:
                valid = ", ".join(c.value for c in JobCategory)
                return f"No matching jobs found: '{category}' is not a valid category. Valid options are: {valid}."
        if city:
            conditions.append({"location": contains(city)})
        if min_salary is not None:
            conditions.append({"salary": {"$gte": Decimal128(Decimal(str(min_salary)))}})
        if skills:
            terms = [t.strip() for t in skills.split(",") if t.strip()]
            conditions.append({"$or": [{field: contains(t)} for t in terms for field in ("title", "description")]})
        if deadline_before:
            try:
                conditions.append({"deadline": {"$lte": day(date.fromisoformat(deadline_before))}})
            except ValueError:
                return "Please provide the deadline date in YYYY-MM-DD format."

        jobs = store.find(db, Job, {"$and": conditions}, sort=[("deadline", 1), ("_id", 1)], limit=10)
        attach_companies(db, jobs)
        if not jobs:
            return "No matching jobs were found matching these criteria."
        lines = [
            f"ID: {j.id} | Title: {j.title} | Company: {j.company.name} | "
            f"Location: {j.location} | Category: {j.category.value} | "
            f"Salary: {'$' + format(float(j.salary), ',.2f') if j.salary is not None else 'not listed'} | "
            f"Deadline: {j.deadline.isoformat() if j.deadline else 'none'}"
            for j in jobs
        ]
        return "\n".join(lines)
    except Exception:
        return "Search could not be completed right now. Please try refining your search terms."
    
def get_job_details(student_id, job_id):
    """Return one job, its company details, and recent posting info."""
    try:
        try:
            job_id = int(job_id)
        except (TypeError, ValueError):
            return f"Note: '{job_id}' is not a valid numeric job id. Please use an ID from search results."

        db = get_database()
        job = store.get(db, Job, job_id)
        if job is None:
            return f"No job was found with ID {job_id}."
        attach_companies(db, [job])

        c = job.company
        company_name = c.name if c else "Unknown Company"
        company_location = c.location if c else "Unknown Location"
            
        posted = job.posting_date
        days_ago = (date.today() - posted).days if posted else None
            
        lines = [
            f"Job ID: {job.id}",
            f"Title: {job.title}",
            f"Category: {job.category.value if hasattr(job.category, 'value') else job.category}",
            f"Location: {job.location}",
            f"Salary: {'$' + format(float(job.salary), ',.2f') if job.salary is not None else 'not listed'}",
            f"Posted: {posted.isoformat() if posted else 'unknown'}"
            + (f" ({days_ago} days ago)" if days_ago is not None else ""),
            f"Deadline: {job.deadline.isoformat() if job.deadline else 'none'}",
            f"Description: {job.description or 'none'}",
            f"Company: {company_name} ({company_location})",
        ]
        if c:
            for label, attr in [("Company description", "description"), ("Contact email", "email"), ("Contact phone", "phone")]:
                value = getattr(c, attr, None)
                if value:
                    lines.append(f"{label}: {value}")
        return "\n".join(lines)
    except Exception:
        return f"Could not load details for job {job_id} at this time."  # Avoid 'Error' keyword
    
def search_events(student_id, name=None, city=None, date_from=None, date_to=None, major=None):
    """Find upcoming events by name, city, date range, or major eligibility."""
    try:
        db = get_database()
        today = date.today()
        conditions = [{"date": {"$gte": day(today)}}]       # upcoming only

        if name:
            conditions.append({"name": contains(name)})
        if city:
            conditions.append({"location": contains(city)})
        try:
            if date_from:
                conditions.append({"date": {"$gte": day(date.fromisoformat(date_from))}})
            if date_to:
                conditions.append({"date": {"$lte": day(date.fromisoformat(date_to))}})
        except ValueError:
            return "Please provide event dates in YYYY-MM-DD format."
        if major:
            conditions.append({"$or": [{"eligibility": contains(major)}, {"eligibility": "All majors"}]})

        events = store.find(db, Event, {"$and": conditions}, sort=[("date", 1), ("time", 1), ("_id", 1)], limit=10)
        if not events:
            return "No matching upcoming events found."
        lines = [
            f"ID: {e.id} | Name: {e.name} | Date: {e.date.isoformat()}"
            f"{' ' + e.time.strftime('%H:%M') if e.time else ''} | "
            f"Location: {e.location} | Eligibility: {e.eligibility}"
            for e in events
        ]
        return "\n".join(lines)
    except Exception:
        return "Event search could not be completed at this time."

def save_job_or_event(student_id, item_type=None, item_id=None):
    """Save a job, or register for an event, for the current student.

    State-changing, so the agent loop asks the student to confirm BEFORE this runs
    (agent.GATED_TOOLS / confirmation.confirm_action). Always returns a string."""
    try:
        item_type = (item_type or "").strip().lower()
        if item_type not in ("job", "event") or item_id is None:
            return "Please specify item_type ('job' or 'event') and a numeric item_id to save."
        try:
            item_id = int(item_id)
        except (TypeError, ValueError):
            return f"'{item_id}' is not a valid numeric id."
        db = get_database()
        if item_type == "job":
            job = saved_service.save_job(db, student_id, item_id)
            return f"Saved job #{item_id}: {job.title} at {job.company.name}."
        student = store.get(db, Student, student_id)
        if student is None:
            return "Could not find the current student."
        registration = event_service.register_for_event(db, student, item_id)
        event = registration.event
        return f"Registered for event #{item_id}: {event.name} on {event.date.isoformat()}."
    except DomainError as e:
        return f"Could not save: {e.message}"
    except Exception:
        return f"Unable to complete saving the {item_type or 'item'} right now."

# Register them in your TOOL_REGISTRY dictionary
TOOL_REGISTRY = {
    "get_student_preferences": get_student_preferences,
    "search_jobs": search_jobs,
    "get_job_details": get_job_details,
    "search_events": search_events,
    "save_job_or_event": save_job_or_event
}

TOOL_SCHEMAS = [GET_STUDENT_PREFERENCES_SCHEMA, SEARCH_JOBS_SCHEMA, GET_JOB_DETAILS_SCHEMA, SEARCH_EVENTS_SCHEMA, SAVE_JOB_OR_EVENT_SCHEMA]