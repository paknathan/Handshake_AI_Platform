"""
The AI assistant for the web app: per-student conversation memory plus the
confirmation hand-off for gated tools.

Conversations live in MongoDB (`conversations`, one document per student), not in process
memory, so any replica of the assistant service can continue a chat and a restart loses nothing.
They are NOT kept in the session cookie: tool results make the history far bigger than the
~4 KB a cookie can hold.

One message at a time per student: a short lease on the document replaces the in-process lock
(which cannot work across replicas). A second message that arrives while the first is still being
answered is refused with a clear message instead of racing it.
"""
from datetime import timedelta

from pymongo import ReturnDocument
from pymongo.database import Database

from core import db as store
from assistant.agent import export_pending, restore_pending, resume_assistant, run_assistant
from assistant.platform import get_platform, reset_session, use_session
from assistant.confirmation import reset_approver, use_approver, web_approver
from core.exceptions import BadRequestError

LEASE = timedelta(seconds=180)  # longer than the slowest model answer; frees itself if a worker dies


def _acquire(db: Database, student_id: int) -> dict:
    """Take this student's conversation for one request, creating it if needed."""
    now = store.utcnow()
    try:
        db.conversations.update_one(
            {"_id": student_id},
            {"$setOnInsert": {"messages": [], "pending": None, "lease_until": None, "updated_at": now}},
            upsert=True,
        )
    except store.DuplicateKeyError:  # another replica created it a moment ago
        pass
    row = db.conversations.find_one_and_update(
        {"_id": student_id, "$or": [{"lease_until": None}, {"lease_until": {"$lte": now}}]},
        {"$set": {"lease_until": now + LEASE}},
        return_document=ReturnDocument.AFTER,
    )
    if row is None:
        raise BadRequestError("Your previous message is still being answered. Please wait a moment.")
    return row


def _release(db: Database, student_id: int, messages: list | None = None, pending: dict | None = None, save: bool = False) -> None:
    changes = {"lease_until": None}
    if save:
        changes.update(messages=messages, pending=pending, updated_at=store.utcnow())
    db.conversations.update_one({"_id": student_id}, {"$set": changes})


def _pending_action(pending: dict | None) -> dict | None:
    if not pending:
        return None
    call = pending["call"]
    return {"tool_name": call["name"], "arguments": call["arguments"]}


def platform_status() -> dict:
    """Shown on the assistant service's /health: can it reach the job, event and student services it depends on?"""
    return {"platform": get_platform().health()}


def chat(db: Database, student_id: int, message: str, session_token: str | None = None) -> dict:
    """Answer one chat message. Take the student's stored conversation (and refuse if a confirmation is still
    waiting), run the assistant loop, then store the new messages and any pending confirmation. The lease is
    released whatever happens, so a failed request can never leave the conversation locked.
    """
    row = _acquire(db, student_id)
    saved = False
    try:
        if row["pending"]:
            raise BadRequestError("Please approve or decline the pending action first.")
        conversation, pending = row["messages"], {}
        token, session = use_approver(web_approver), use_session(session_token)
        try:
            reply = run_assistant(message, conversation, student_id=student_id, pending=pending)
        finally:
            reset_approver(token)
            reset_session(session)
        stored = export_pending(pending) if pending else None
        _release(db, student_id, conversation, stored, save=True)
        saved = True
        return {"reply": reply, "pending_action": _pending_action(stored)}
    finally:
        if not saved:
            _release(db, student_id)


def confirm(db: Database, student_id: int, approved: bool, session_token: str | None = None) -> dict:
    """The student's Approve / Decline answer to a paused action: rebuild the paused turn from what was stored,
    let the assistant continue, and store the result (which may pause again if there is another gated action).
    """
    row = _acquire(db, student_id)
    saved = False
    try:
        if not row["pending"]:
            raise BadRequestError("There is no pending action to confirm.")
        conversation = row["messages"]
        pending = restore_pending(row["pending"], conversation, student_id)
        token, session = use_approver(web_approver), use_session(session_token)
        try:
            reply = resume_assistant(approved, conversation, pending, student_id=student_id)
        finally:
            reset_approver(token)
            reset_session(session)
        stored = export_pending(pending) if pending else None
        _release(db, student_id, conversation, stored, save=True)
        saved = True
        return {"reply": reply, "pending_action": _pending_action(stored)}
    finally:
        if not saved:
            _release(db, student_id)
