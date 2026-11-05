"""application-svc (port 9057): a student applying with a PDF resume and tracking applications, and a company
reviewing its applicants and previewing resumes.
"""
from apps.factory import create_app
from routers import application_routes, company_applicant_routes

app = create_app("application", [application_routes.router, company_applicant_routes.router])
