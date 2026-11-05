from apps.factory import create_app
from routers import company_routes

app = create_app("company", [company_routes.router])
