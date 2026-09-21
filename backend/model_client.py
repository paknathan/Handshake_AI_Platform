"""
Single point of contact for all Ollama calls, per the lab requirement that
nothing else in the application may call Ollama directly.

Week 1 scope: stub only, wired to Ollama's /api/chat endpoint, unused by
the rest of the app until Part B (the agent loop) is built.
"""
import os
import requests
from dotenv import load_dotenv

load_dotenv()

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:8b")


class ModelClient:
    """Wraps the local Ollama model. All model calls in this project must
    go through this class's complete() method."""

    def __init__(self, model: str = OLLAMA_MODEL, host: str = OLLAMA_HOST):
        self.model = model
        self.host = host

    def complete(self, messages: list, tools: list = None) -> dict:
        """
        Send a chat completion request to Ollama.

        messages: list of {"role": ..., "content": ...} dicts
        tools: optional list of tool JSON schemas (added in Part B)

        Returns Ollama's raw response dict. Tool-calling / parsing logic
        is added when the agent loop (Part B) is built.
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools

        response = requests.post(f"{self.host}/api/chat", json=payload, timeout=60)
        response.raise_for_status()
        return response.json()


if __name__ == "__main__":
    # Quick manual smoke test: `python model_client.py`
    # Requires `ollama serve` running locally with OLLAMA_MODEL pulled.
    client = ModelClient()
    result = client.complete([{"role": "user", "content": "Say hello in five words."}])
    print(result)
