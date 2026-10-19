#assistant_tools.py
import json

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
                    "description": "Job title or keyword (e.g., 'internship', 'data scientist')."
                },
                "company": {
                    "type": "string",
                    "description": "Company name."
                },
                "category": {
                    "type": "string",
                    "description": "Job category or field."
                },
                "city": {
                    "type": "string",
                    "description": "City where the job is located (derived from student preferences)."
                },
                "salary": {
                    "type": "number",
                    "description": "Minimum salary requirement."
                },
                "skills": {
                    "type": "string",
                    "description": "Required skills separated by commas."
                },
                "deadline": {
                    "type": "string",
                    "description": "Application deadline filter."
                }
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
            "Return the current student's saved job and event preferences "
            "(preferred city, category, role). Call this FIRST whenever the student "
            "says 'my city', 'near me', or refers to their saved preferences, and use "
            "the result to fill in search filters. Takes no arguments."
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
                    "type": "string",
                    "description": "The job's ID exactly as returned by search_jobs (e.g. 'job_001)."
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
        "description": "Find upcoming events by name, city, date, major, or eligibility. Return a short formatted list and handle no matches.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    }
}

SAVE_JOB_OR_EVENT_SCHEMA = {
    "type": "function",
    "function": {
        "name": "save_job_or_event",
        "description": "Save a job or event for the current student.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    }
}

# Example mock database or data source for your lab
JOBS_DB = [
    {
        "id": "job_001",
        "title": "Data Science Intern",
        "company": "TechCorp",
        "location": "San Jose",
        "category": "Engineering",
        "salary": 75000,
        "skills": "Python, PyTorch, SQL",
        "deadline": "2026-11-01"
    },
    # Add more mock jobs as required by your lab data
]

def get_student_preferences(student_id):
    try:
        # 1. Query your DB for this student's saved preferences.
        #    (Which table/columns hold them? Check models/ and init_db.py.)
        prefs = ...   # e.g. a row/dict, or None

        # 2. Decide whether anything is actually saved.
        if not prefs or not any(prefs.values()):
            return "This student has no saved job or event preferences."

        # 3. Format only the fields that have values.
        ...
        return "Saved preferences: ..."
    except Exception as e:
        return f"Error retrieving preferences: {e}"

def search_jobs(student_id, title=None, company=None, category=None, city=None, salary=None, skills=None, deadline=None):
    """Filter jobs by title, company, category, city, salary, skills, and deadline."""
    results = []
    
    for job in JOBS_DB:
        # Match filters if provided
        if title and title.lower() not in job["title"].lower():
            continue
        if company and company.lower() not in job["company"].lower():
            continue
        if category and category.lower() not in job["category"].lower():
            continue
        if city and city.lower() not in job["location"].lower():
            continue
        if salary and job["salary"] < salary:
            continue
        if skills and not any(s.strip().lower() in job["skills"].lower() for s in skills.split(",")):
            continue
        if deadline and job["deadline"] > deadline:
            continue
        
        results.append(job)
        
    if not results:
        return "No matching jobs found." # Plain no-match message per requirements
        
    # Format required fields: id, title, company, location, category, salary, deadline
    formatted = [
        f"ID: {j['id']} | Title: {j['title']} | Company: {j['company']} | Location: {j['location']} | "
        f"Category: {j['category']} | Salary: ${j['salary']} | Deadline: {j['deadline']}"
        for j in results
    ]
    return "\n".join(formatted)

def get_job_details(student_id, job_id):
    """Return one job, company details, and recent posting information. Return an error string when the id does not exist."""
    pass

def search_events():
    pass
def save_job_or_event():
    pass

# Register them in your TOOL_REGISTRY dictionary
TOOL_REGISTRY = {
    "get_student_preferences": get_student_preferences,
    "search_jobs": search_jobs,
    "get_job_details": get_job_details,
    "search_events": search_events,
    "save_job_or_event": save_job_or_event
}

TOOL_SCHEMAS = [GET_STUDENT_PREFERENCES_SCHEMA, SEARCH_JOBS_SCHEMA, GET_JOB_DETAILS_SCHEMA, SEARCH_EVENTS_SCHEMA, SAVE_JOB_OR_EVENT_SCHEMA]  # add the rest as you write them