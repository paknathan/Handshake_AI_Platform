#model_client.py
"""
Single point of contact for all Ollama calls, per the lab requirement that
nothing else in the application may call Ollama directly.

Part B scope: a ModelClient interface plus an Ollama-backed implementation.
complete() returns a normalized dict so the agent loop never has to know
Ollama's raw response format:

    {"content": str, "tool_calls": [{"name": str, "arguments": dict}, ...]}
"""
import json
import os
import re
from abc import ABC, abstractmethod

import requests
from dotenv import load_dotenv

load_dotenv()

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:8b")
# The context window we ask Ollama for (num_ctx), set explicitly so the percentage shown to the student is real.
CONTEXT_WINDOW = int(os.getenv("OLLAMA_NUM_CTX", "8192"))


def estimate_tokens(messages: list, tools: list | None = None) -> int:
    """Rough token count (about 4 characters per token) of what would be sent. Used when the model does not report
    counts (the test doubles), to compare before/after compaction on the same scale, and as a floor when Ollama
    reports fewer prompt tokens because it reused a cached prompt prefix."""
    text = json.dumps(messages, default=str) + (json.dumps(tools) if tools else "")
    return max(1, len(text) // 4)

# qwen3 can emit its reasoning inline as <think>...</think>; strip it so it
# never leaks into answers shown to the student.
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def _parse_arguments(raw):
    """Ollama normally returns arguments as a dict. Some models return a JSON string;
    parse it if we can, otherwise hand the raw value on so the agent can flag it as malformed."""
    if raw is None or raw == "":
        return {}
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except ValueError:
            return raw
    return raw


class ModelClient(ABC):
    """Interface for the language model. The agent loop depends only on this."""

    @abstractmethod
    def complete(self, messages: list, tools: list | None = None) -> dict:
        """
        Send a chat completion request.

        messages: list of {"role": ..., "content": ...} dicts
                  (roles: system, user, assistant, tool)
        tools: optional list of tool JSON schemas

        Returns {"content": str, "tool_calls": [{"name": str, "arguments": dict}, ...]}.
        tool_calls is an empty list when the model gave a final answer.
        """

    def complete_json(self, messages: list) -> dict:
        """Ask for a JSON object (no tools) and return it parsed. Raises ValueError if the answer holds none.
        Used by the memory worker (learning and consolidation)."""
        return parse_json_object(self.complete(messages)["content"])


def parse_json_object(text: str) -> dict:
    """The JSON object in a model's answer (tolerates ```json fences or a sentence around it)."""
    text = _THINK_RE.sub("", text or "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("the answer contains no JSON object")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("the answer is not a JSON object")
    return data


class OllamaModelClient(ModelClient):
    """Ollama-backed implementation. All model calls in this project must
    go through this class's complete() method."""

    def __init__(
        self,
        model: str = OLLAMA_MODEL,
        host: str = OLLAMA_HOST,
        temperature: float = 0.2,
        timeout: int = 300,
    ):
        self.model = model
        self.host = host
        self.temperature = temperature
        self.timeout = timeout

    def complete_json(self, messages: list) -> dict:
        """Ollama's JSON mode: the answer is constrained to valid JSON."""
        payload = {"model": self.model, "messages": messages, "stream": False, "think": False, "format": "json",
                   "options": {"temperature": self.temperature, "num_ctx": 8192}}
        response = requests.post(f"{self.host}/api/chat", json=payload, timeout=self.timeout)
        response.raise_for_status()
        return parse_json_object(response.json().get("message", {}).get("content") or "")

    def complete(self, messages: list, tools: list | None = None, timeout: float | None = None) -> dict:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False, #skip qwen3's long reasoning phase
            "options": {"temperature": self.temperature, "num_ctx": CONTEXT_WINDOW},  # steadier tool-calling
        }
        if tools:
            payload["tools"] = tools

        response = requests.post(
            f"{self.host}/api/chat", json=payload, timeout=min(timeout or self.timeout, self.timeout)
        )
        response.raise_for_status()
        data = response.json()
        message = data.get("message", {})

        content = _THINK_RE.sub("", message.get("content") or "").strip()
        tool_calls = [
            {
                "name": call["function"]["name"],
                "arguments": _parse_arguments(call["function"].get("arguments")),
            }
            for call in (message.get("tool_calls") or [])
        ]
        # Token tracking (Part 6): Ollama reports the prompt and completion tokens of every call, and how long the model
        # itself worked (in ns); the gap to our own wall-clock time is time spent waiting for the model to be free.
        usage = {
            "prompt_tokens": data.get("prompt_eval_count"),
            "completion_tokens": data.get("eval_count"),
            "total_ms": round(data["total_duration"] / 1e6, 1) if data.get("total_duration") else None,
            "load_ms": round(data["load_duration"] / 1e6, 1) if data.get("load_duration") else None,
        }
        return {"content": content, "tool_calls": tool_calls, "usage": usage}


if __name__ == "__main__":
    # Quick manual smoke test: `python model_client.py`
    # Requires `ollama serve` running locally with OLLAMA_MODEL pulled.
    client = OllamaModelClient()

    print("Plain completion:")
    print(client.complete([{"role": "user", "content": "Say hello in five words."}]))

    print("\nTool-call completion:")
    demo_tools = [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get the current weather for a city.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string", "description": "City name"}
                    },
                    "required": ["city"],
                },
            },
        }
    ]
    print(
        client.complete(
            [{"role": "user", "content": "What's the weather in San Jose?"}],
            tools=demo_tools,
        )
    )