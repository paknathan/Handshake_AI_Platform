from apps.factory import create_app
from routers import company_job_routes, job_routes

app = create_app("job", [job_routes.router, company_job_routes.router])
