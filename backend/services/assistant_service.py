"""
The AI assistant for the web app: per-student conversation memory plus the
confirmation hand-off for gated tools.

Conversations live in server memory (one per student, lost on restart). They are
NOT kept in the session cookie: tool results make the history far bigger than the
~4 KB a cookie can hold, so follow-up questions would silently lose their context.
"""
import threading

from agent import resume_assistant, run_assistant
from confirmation import reset_approver, use_approver, web_approver
from exceptions import BadRequestError


class _ChatSession:
    def __init__(self):
        self.conversation: list = []
        self.pending: dict = {}  # filled while the student has an Approve/Decline question open
        self.lock = threading.Lock()


_sessions: dict[int, _ChatSession] = {}
_registry_lock = threading.Lock()


def _session(student_id: int) -> _ChatSession:
    with _registry_lock:
        return _sessions.setdefault(student_id, _ChatSession())


def _pending_action(session: _ChatSession) -> dict | None:
    if not session.pending:
        return None
    call = session.pending["call"]
    return {"tool_name": call["name"], "arguments": call["arguments"]}


def chat(student_id: int, message: str) -> dict:
    session = _session(student_id)
    with session.lock:
        if session.pending:
            raise BadRequestError("Please approve or decline the pending action first.")
        token = use_approver(web_approver)
        try:
            reply = run_assistant(message, session.conversation, student_id=student_id, pending=session.pending)
        finally:
            reset_approver(token)
        return {"reply": reply, "pending_action": _pending_action(session)}


def confirm(student_id: int, approved: bool) -> dict:
    session = _session(student_id)
    with session.lock:
        if not session.pending:
            raise BadRequestError("There is no pending action to confirm.")
        token = use_approver(web_approver)
        try:
            reply = resume_assistant(approved, session.conversation, session.pending, student_id=student_id)
        finally:
            reset_approver(token)
        return {"reply": reply, "pending_action": _pending_action(session)}
