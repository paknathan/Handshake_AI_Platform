"""assistant-svc (port 9059): the AI assistant (/assistant/chat and /assistant/confirm). It is the only service
that talks to the language model (Ollama). It reaches jobs, events and preferences by calling the other services over
HTTP, and its /health says whether it can reach them.
"""
from apps.factory import create_app
from routers import assistant_routes
from services import assistant_service

app = create_app("assistant", [assistant_routes.router], health_extra=assistant_service.platform_status)
