"""assistant-svc (port 9059): the AI assistant (/assistant/chat and /assistant/confirm). It is the only service
that talks to the language model (Ollama).
"""
from apps.factory import create_app
from routers import assistant_routes

app = create_app("assistant", [assistant_routes.router])
