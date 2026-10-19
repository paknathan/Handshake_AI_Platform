"""Field types and validators shared by several schema modules."""
from typing import Annotated
from pydantic import StringConstraints


def _text(max_length: int, min_length: int = 0):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length)]


def _check_password(v: str) -> str:
    # bcrypt only uses the first 72 bytes; refuse longer ones rather than
    # silently ignoring the rest.
    if len(v.encode("utf-8")) > 72:
        raise ValueError("password must be at most 72 bytes")
    return v


def _check_email_length(v):
    if len(str(v)) > 120:
        raise ValueError("email must be at most 120 characters")
    return v
