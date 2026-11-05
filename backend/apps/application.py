from apps.factory import create_app
from routers import application_routes, company_applicant_routes

app = create_app("application", [application_routes.router, company_applicant_routes.router])
