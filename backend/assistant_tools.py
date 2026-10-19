# assistant_tools.py
from datetime import date
from sqlalchemy import or_, select
from db import SessionLocal
from models import Job, Company, Event, Registration
from models.job import JobCategory
from models.saved_job import SavedJob
from services import preferences_service
from confirmation import confirm_action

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
        "description": "Save a job or register for an event for the current student. Requires item_type ('job' or 'event') and item_id.",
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
        with SessionLocal() as db:
            prefs = preferences_service.load_preferences(db, student_id)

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
    except Exception as e:
        return "Unable to load student preferences at this moment. Please ask the student directly for their search criteria."


def search_jobs(student_id, title=None, company=None, category=None, city=None,
                min_salary=None, skills=None, deadline_before=None, remote=None):
    try:
        today = date.today()
        stmt = (select(Job).join(Company, Job.company_id == Company.id).where(or_(Job.deadline.is_(None), Job.deadline >= today)))

        if remote:
                stmt = stmt.where(Job.location.ilike("%remote%"))
        if title:
            stmt = stmt.where(Job.title.ilike(f"%{title}%"))
        if company:
            stmt = stmt.where(Company.name.ilike(f"%{company}%"))
        if category:
            key = category.strip().lower().replace("-", "_").replace(" ", "_")
            try:
                stmt = stmt.where(Job.category == JobCategory(key))
            except ValueError:
                valid = ", ".join(c.value for c in JobCategory)
                return f"No matching jobs found: '{category}' is not a valid category. Valid options are: {valid}."
        if city:
            stmt = stmt.where(Job.location.ilike(f"%{city}%"))
        if min_salary is not None:
            stmt = stmt.where(Job.salary >= min_salary)
        if skills:
            terms = [t.strip() for t in skills.split(",") if t.strip()]
            stmt = stmt.where(or_(*[or_(Job.title.ilike(f"%{t}%"), Job.description.ilike(f"%{t}%"))
                                    for t in terms]))
        if deadline_before:
            try:
                stmt = stmt.where(Job.deadline <= date.fromisoformat(deadline_before))
            except ValueError:
                return "Please provide the deadline date in YYYY-MM-DD format."

        stmt = stmt.order_by(Job.deadline).limit(10)

        with SessionLocal() as db:
            jobs = db.scalars(stmt).all()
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
    except Exception as e:
        return "Search could not be completed right now. Please try refining your search terms."
    
def get_job_details(student_id, job_id):
    """Return one job, its company details, and recent posting info."""
    try:
        try:
            job_id = int(job_id)
        except (TypeError, ValueError):
            return f"Note: '{job_id}' is not a valid numeric job id. Please use an ID from search results."

        with SessionLocal() as db:
            job = db.get(Job, job_id)
            if job is None:
                return f"No job was found with ID {job_id}."
            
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
    except Exception as e:
        return f"Could not load details for job {job_id} at this time."  # Avoid 'Error' keyword
    
def search_events(student_id, name=None, city=None, date_from=None, date_to=None, major=None):
    """Find upcoming events by name, city, date range, or major eligibility."""
    try:
        today = date.today()
        stmt = select(Event).where(Event.date >= today)       # upcoming only

        if name:
            stmt = stmt.where(Event.name.ilike(f"%{name}%"))
        if city:
            stmt = stmt.where(Event.location.ilike(f"%{city}%"))
        try:
            if date_from:
                stmt = stmt.where(Event.date >= date.fromisoformat(date_from))
            if date_to:
                stmt = stmt.where(Event.date <= date.fromisoformat(date_to))
        except ValueError:
            return "Please provide event dates in YYYY-MM-DD format."
        if major:
            stmt = stmt.where(or_(Event.eligibility.ilike(f"%{major}%"),
                                  Event.eligibility == "All majors"))

        stmt = stmt.order_by(Event.date, Event.time).limit(10)

        with SessionLocal() as db:
            events = db.scalars(stmt).all()
            if not events:
                return "No matching upcoming events found."
            lines = [
                f"ID: {e.id} | Name: {e.name} | Date: {e.date.isoformat()}"
                f"{' ' + e.time.strftime('%H:%M') if e.time else ''} | "
                f"Location: {e.location} | Eligibility: {e.eligibility}"
                for e in events
            ]
        return "\n".join(lines)
    except Exception as e:
        return "Event search could not be completed at this time."

def save_job_or_event(student_id, item_type=None, item_id=None, job_id=None, event_id=None, auto_approve=False):
    if not item_type:
        if job_id is not None:
            item_type = "job"
            item_id = job_id
        elif event_id is not None:
            item_type = "event"
            item_id = event_id

    if not item_type or item_id is None:
        return "Please specify both item_type ('job' or 'event') and item_id to save."

    item_type = item_type.strip().lower()

    approved = confirm_action("save_job_or_event", {"item_type": item_type, "item_id": item_id}, auto_approve=auto_approve)
    if not approved:
        return "Action cancelled: the student declined the confirmation prompt to save this item."

    try:
        with SessionLocal() as db:
            if item_type == "job":
                job = db.get(Job, item_id)
                if not job:
                    return f"No job found with ID {item_id}."
                
                saved_item = SavedJob(student_id=student_id, job_id=item_id)
                db.add(saved_item)
                db.commit()
                return f"Successfully saved job #{item_id}: {job.title} at {job.company.name}."

            elif item_type == "event":
                event = db.get(Event, item_id)
                if not event:
                    return f"No event found with ID {item_id}."
                
                registration = Registration(student_id=student_id, event_id=item_id)
                db.add(registration)
                db.commit()
                return f"Successfully registered for event #{item_id}: {event.name} on {event.date.isoformat()}."
            else:
                return f"Unknown item type '{item_type}'. Must be 'job' or 'event'."
    except Exception as e:
        return f"Unable to complete saving {item_type} right now."

# Register them in your TOOL_REGISTRY dictionary
TOOL_REGISTRY = {
    "get_student_preferences": get_student_preferences,
    "search_jobs": search_jobs,
    "get_job_details": get_job_details,
    "search_events": search_events,
    "save_job_or_event": save_job_or_event
}

TOOL_SCHEMAS = [GET_STUDENT_PREFERENCES_SCHEMA, SEARCH_JOBS_SCHEMA, GET_JOB_DETAILS_SCHEMA, SEARCH_EVENTS_SCHEMA, SAVE_JOB_OR_EVENT_SCHEMA]