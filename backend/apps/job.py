"""job-svc (port 9056): students searching jobs and reading details, and a company posting and listing its jobs.
"""
from apps.factory import create_app
from routers import company_job_routes, job_routes

app = create_app("job", [job_routes.router, company_job_routes.router])
