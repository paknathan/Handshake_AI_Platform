"""student-svc (port 9054): sign up / log in / log out for students AND companies (/auth), the student
profile and directory, preferences, notifications, and the public profile pictures.
"""
from apps.factory import create_app
from routers import auth_routes, notification_routes, preferences_routes, student_routes

app = create_app("student", [auth_routes.router, student_routes.router, preferences_routes.router, notification_routes.router], pictures=True)
