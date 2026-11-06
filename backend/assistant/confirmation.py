"""
Confirmation gate for state-changing assistant tools (Part C).

confirm_action() is the only place that decides whether a gated tool may run.
How the student is asked depends on where the assistant is running:

  * command line (run_tests.py, evals): a y/n prompt on the terminal; no answer
    (closed stdin) counts as "no";
  * web: the HTTP request can't wait on a terminal, so the web service installs
    an approver that raises ConfirmationRequired. The agent loop catches it,
    pauses, and the browser shows Approve / Decline buttons.

Read-only tools are never gated (see agent.GATED_TOOLS).
"""
import contextvars
from typing import Callable

Approver = Callable[[str, dict], bool]


class ConfirmationRequired(Exception):
    """Raised by the web approver: the student has not answered yet."""

    def __init__(self, tool_name: str, arguments: dict):
        super().__init__(f"confirmation required for {tool_name}")
        self.tool_name = tool_name
        self.arguments = arguments


def cli_approver(tool_name: str, arguments: dict) -> bool:
    try:
        answer = input(f"Assistant wants to run '{tool_name}' with {arguments}. Approve? (y/n): ")
    except EOFError:
        return False
    return answer.strip().lower() in ("y", "yes")


def web_approver(tool_name: str, arguments: dict) -> bool:
    raise ConfirmationRequired(tool_name, arguments)


_approver: contextvars.ContextVar[Approver | None] = contextvars.ContextVar("approver", default=None)


def use_approver(approver: Approver | None):
    """Install an approver for the current context. Returns a token for reset_approver()."""
    return _approver.set(approver)


def reset_approver(token) -> None:
    _approver.reset(token)


def confirm_action(tool_name: str, arguments: dict, auto_approve: bool = False) -> bool:
    """True if the student approves running `tool_name`, False if they decline."""
    if auto_approve:
        return True
    return bool((_approver.get() or cli_approver)(tool_name, arguments))
