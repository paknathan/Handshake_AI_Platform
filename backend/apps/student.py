from apps.factory import create_app
from routers import auth_routes, preferences_routes, student_routes

app = create_app("student", [auth_routes.router, student_routes.router, preferences_routes.router], pictures=True)
