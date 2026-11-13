"""
Guardrail 6, secrets: remove passwords, tokens and keys from text before it is shown to a student or written to a log.

Applied to every tool result before the model sees it, to every assistant reply, to the compaction summary and to the
JSON log lines (core.tracing.log_event). The patterns are deliberately about SECRETS; other students' private data is
kept out a different way: no assistant tool can read another student at all (the student id is injected by the agent
loop, never chosen by the model, and the services check ownership again).
"""
import re

MARK = "[REDACTED]"

_PATTERNS = [
    # key=value and key: value forms (password=..., "api_key": "...", token: ...)
    (re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?key|auth[_-]?token|session[_-]?token|token)"
                r"(\"?\s*[:=]\s*\"?)([^\s\"',;]{4,})"), lambda m: f"{m.group(1)}{m.group(2)}{MARK}"),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9_\-.=]{10,}"), lambda m: f"Bearer {MARK}"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"), lambda m: MARK),                          # OpenAI-style keys
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), lambda m: MARK),                               # AWS access key ids
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"), lambda m: MARK),                       # GitHub tokens
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"), lambda m: MARK),  # JWTs
    (re.compile(r"(mongodb(?:\+srv)?://)[^:/\s@]+:[^@\s]+@"), lambda m: f"{m.group(1)}{MARK}@"),       # DB passwords
    (re.compile(r"(?i)\bp05_session=[A-Za-z0-9_\-]+"), lambda m: f"p05_session={MARK}"),  # our session cookie
]


def redact_count(text: str) -> tuple[str, int]:
    """The text with secrets replaced, and how many were replaced."""
    if not text:
        return text, 0
    total = 0
    for pattern, replace in _PATTERNS:
        text, n = pattern.subn(replace, text)
        total += n
    return text, total


def redact(text: str) -> str:
    return redact_count(text)[0]
