"""The tools the language model may call. The agent loop (agent.py) validates every call against the schema
below, injects `student_id` itself (the model can never choose whose data to read) and gates `save_job_or_event`
behind the student's confirmation. Every tool returns a plain string and never raises.

The tools do not query anything themselves: they ask the platform layer (platform.py), which calls the job, event
and student services over HTTP when it runs as its own service. A tool only validates its inputs and words the answer.
"""
import contextvars
import logging
import time
from datetime import date

from assistant.platform import get_platform
from core.db import PyMongoError
from core.exceptions import DomainError, ServiceUnavailableError
from models import JobCategory

log = logging.getLogger("assistant.tools")

# Guardrail 7: a RECOVERABLE failure (a service or the database briefly unreachable) is retried exactly once.
# Anything else (not found, bad request) is not retried: trying again would give the same answer.
RECOVERABLE = (ServiceUnavailableError, PyMongoError, ConnectionError, TimeoutError)
RETRY_PAUSE_SECONDS = 0.2

# How many retries the tool call now running needed (read by the agent loop for its stats and the trace).
retries: contextvars.ContextVar[int] = contextvars.ContextVar("tool_retries", default=0)


def _platform(method: str, *args, **kwargs):
    """Call the platform, retrying a recoverable failure once. A second failure propagates to the tool, which turns
    it into a plain message for the model."""
    try:
        return getattr(get_platform(), method)(*args, **kwargs)
    except RECOVERABLE as exc:
        retries.set(retries.get() + 1)
        log.warning("platform.%s failed (%s: %s); retrying once", method, type(exc).__name__, exc)
        time.sleep(RETRY_PAUSE_SECONDS)
        return getattr(get_platform(), method)(*args, **kwargs)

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

def _money(value) -> str:
    return "$" + format(float(value), ",.2f") if value is not None else "not listed"


def get_student_preferences(student_id):
    """Return the current student's saved job and event preferences as a string."""
    try:
        prefs = _platform("preferences", student_id)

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
    """Find open jobs matching whichever filters the model supplied (all optional, all combined): jobs whose deadline
    has passed are always left out (jobs with no deadline stay in). Checks the category and the date first, then asks
    the platform for at most 10 results, soonest deadline first.
    """
    try:
        valid_category = None
        if category:
            key = category.strip().lower().replace("-", "_").replace(" ", "_")
            try:
                valid_category = JobCategory(key)
            except ValueError:
                valid = ", ".join(c.value for c in JobCategory)
                return f"No matching jobs found: '{category}' is not a valid category. Valid options are: {valid}."
        before = None
        if deadline_before:
            try:
                before = date.fromisoformat(deadline_before)
            except ValueError:
                return "Please provide the deadline date in YYYY-MM-DD format."

        jobs = _platform("search_jobs",
            title=title, company=company, category=valid_category.value if valid_category else None, city=city,
            min_salary=min_salary, skills=skills, deadline_before=before, remote=bool(remote),
            open_only=True, order="deadline", limit=10)
        if not jobs:
            return "No matching jobs were found matching these criteria."
        return "\n".join(
            f"ID: {j['id']} | Title: {j['title']} | Company: {j['company_name']} | "
            f"Location: {j['location']} | Category: {j['category']} | "
            f"Salary: {_money(j['salary'])} | Deadline: {j['deadline'] or 'none'}"
            for j in jobs
        )
    except Exception:
        return "Search could not be completed right now. Please try refining your search terms."


def get_job_details(student_id, job_id):
    """Return one job, its company details, and recent posting info."""
    try:
        try:
            job_id = int(job_id)
        except (TypeError, ValueError):
            return f"Note: '{job_id}' is not a valid numeric job id. Please use an ID from search results."

        job = _platform("job_details", job_id)
        if job is None:
            return f"No job was found with ID {job_id}."

        posted = date.fromisoformat(job["posting_date"]) if job.get("posting_date") else None
        days_ago = (date.today() - posted).days if posted else None
        lines = [
            f"Job ID: {job['id']}",
            f"Title: {job['title']}",
            f"Category: {job['category']}",
            f"Location: {job['location']}",
            f"Salary: {_money(job['salary'])}",
            f"Posted: {job['posting_date'] or 'unknown'}" + (f" ({days_ago} days ago)" if days_ago is not None else ""),
            f"Deadline: {job['deadline'] or 'none'}",
            f"Description: {job['description'] or 'none'}",
            f"Company: {job['company_name']} ({job.get('company_location') or 'Unknown Location'})",
        ]
        if job.get("company_description"):
            lines.append(f"Company description: {job['company_description']}")
        if job.get("company_contact_info"):
            lines.append(f"Company contact: {job['company_contact_info']}")
        return "\n".join(lines)
    except Exception:
        return f"Could not load details for job {job_id} at this time."  # Avoid 'Error' keyword


def search_events(student_id, name=None, city=None, date_from=None, date_to=None, major=None):
    """Find upcoming events by name, city, date range, or major eligibility (at most 10, soonest first)."""
    try:
        try:
            start = date.fromisoformat(date_from) if date_from else None
            end = date.fromisoformat(date_to) if date_to else None
        except ValueError:
            return "Please provide event dates in YYYY-MM-DD format."

        events = _platform("search_events", q=name, city=city, date_from=start, date_to=end, major=major, limit=10)
        if not events:
            return "No matching upcoming events found."
        return "\n".join(
            f"ID: {e['id']} | Name: {e['name']} | Date: {e['date']}{' ' + e['time'][:5] if e.get('time') else ''} | "
            f"Location: {e['location']} | Eligibility: {e['eligibility']}"
            for e in events
        )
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
        if item_type == "job":
            job = _platform("save_job", student_id, item_id)
            return f"Saved job #{item_id}: {job['title']} at {job['company_name']}."
        registration = _platform("register_event", student_id, item_id)
        return f"Registered for event #{item_id}: {registration['event_name']} on {registration['date']}."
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