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
    """Return the current student's saved job and event preferences[cite: 3]."""
    # Replace with your actual database/file lookup logic for the student
    # Example return value:
    return json.dumps({
        "student_id": student_id,
        "preferred_city": "San Jose",
        "preferred_category": "Data Science",
        "target_role": "internship"
    })

def search_jobs(student_id, title=None, company=None, category=None, city=None, salary=None, skills=None, deadline=None):
    """Filter jobs by title, company, category, city, salary, skills, and deadline[cite: 3]."""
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
        return "No matching jobs found." # Plain no-match message per requirements[cite: 3]
        
    # Format required fields: id, title, company, location, category, salary, deadline[cite: 3]
    formatted = [
        f"ID: {j['id']} | Title: {j['title']} | Company: {j['company']} | Location: {j['location']} | "
        f"Category: {j['category']} | Salary: ${j['salary']} | Deadline: {j['deadline']}"
        for j in results
    ]
    return "\n".join(formatted)

# Register them in your TOOL_REGISTRY dictionary
TOOL_REGISTRY = {
    "get_student_preferences": get_student_preferences,
    "search_jobs": search_jobs,
    # Add other tools here...
}