"""company-svc (port 9055): a company's own profile and logo, and its view of the student directory.
"""
from apps.factory import create_app
from routers import company_routes

app = create_app("company", [company_routes.router])
