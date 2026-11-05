from apps.factory import create_app
from routers import assistant_routes

app = create_app("assistant", [assistant_routes.router])
