"""event-svc (port 9058): browsing and registering for events, a student's registrations, and a company's events.
"""
from apps.factory import create_app
from routers import company_event_routes, event_routes, student_registration_routes

app = create_app("event", [event_routes.router, student_registration_routes.router, company_event_routes.router])
