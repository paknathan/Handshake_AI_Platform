"""
The AI assistant for the web app: per-student conversation memory plus the
confirmation hand-off for gated tools.

Memory has three layers (assistant/memory.py): the rules (`assistant_rules`) and what was learned about the student
(`student_memory`) go into the system prompt; the current session is the `conversations` document below. A session
ends when the student logs in again (a new session cookie) or types /new: its messages are discarded, and the
student's own messages are sent to the memory worker (Kafka topic p05.memory.learn) to learn from. Learning and
consolidation call the model, so they never run inside a chat request.

Commands typed in the chat are answered here, without the model:
    /memory              what the assistant has learned about you
    /memory rules        the rules it always follows
    /memory consolidate  merge duplicates and resolve contradictions now (runs in the memory worker)
    /new                 end this conversation and start a fresh one

Conversations live in MongoDB (`conversations`, one document per student), not in process
memory, so any replica of the assistant service can continue a chat and a restart loses nothing.
They are NOT kept in the session cookie: tool results make the history far bigger than the
~4 KB a cookie can hold.

One message at a time per student: a short lease on the document replaces the in-process lock
(which cannot work across replicas). A second message that arrives while the first is still being
answered is refused with a clear message instead of racing it.
"""
import hashlib
import logging
import uuid
from datetime import timedelta

from pymongo import ReturnDocument
from pymongo.database import Database

from core import db as store
from assistant import memory
from assistant.agent import export_pending, restore_pending, resume_assistant, run_assistant
from assistant.platform import get_platform, reset_session, use_session
from assistant.confirmation import reset_approver, use_approver, web_approver
from core.exceptions import BadRequestError
from messaging import topics
from messaging.bus import publish
from messaging.events import Event

log = logging.getLogger("assistant")

LEASE = timedelta(seconds=180)  # longer than the slowest model answer; frees itself if a worker dies


def _acquire(db: Database, student_id: int) -> dict:
    """Take this student's conversation for one request, creating it if needed."""
    now = store.utcnow()
    try:
        db.conversations.update_one(
            {"_id": student_id},
            {"$setOnInsert": {"messages": [], "pending": None, "session": None, "lease_until": None, "updated_at": now}},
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


def _release(db: Database, student_id: int, messages: list | None = None, pending: dict | None = None, save: bool = False,
             session: str | None = None) -> None:
    changes = {"lease_until": None}
    if save:
        changes.update(messages=messages, pending=pending, updated_at=store.utcnow())
        if session:
            changes["session"] = session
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
        session = _session_marker(session_token)
        if session and row.get("session") and row["session"] != session:
            # The student logged in again: the old conversation (layer 3) ends here.
            _end_session(student_id, row["messages"], row["session"])
            row["messages"], row["pending"] = [], None
        command = message.strip().split()
        if command and command[0].startswith("/"):
            reply, messages, pending_kept = _command(db, student_id, command, row)
            _release(db, student_id, messages, pending_kept, save=True, session=session)
            saved = True
            return {"reply": reply, "pending_action": _pending_action(pending_kept)}
        if row["pending"]:
            raise BadRequestError("Please approve or decline the pending action first.")
        conversation, pending = row["messages"], {}
        context = memory.build_context(db, student_id, message)
        token, session_ctx = use_approver(web_approver), use_session(session_token)
        try:
            reply = run_assistant(message, conversation, student_id=student_id, pending=pending, memory_context=context)
        finally:
            reset_approver(token)
            reset_session(session_ctx)
        stored = export_pending(pending) if pending else None
        _release(db, student_id, conversation, stored, save=True, session=session)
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
        context = memory.build_context(db, student_id, row["pending"].get("user_message", ""))
        pending = restore_pending(row["pending"], conversation, student_id, memory_context=context)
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


# ---------------------------------------------------------------- sessions and memory (Part 3)

def _session_marker(session_token: str | None) -> str | None:
    """Identifies the login session without storing its token (a hash of a hash, never the cookie value)."""
    if not session_token:
        return None
    return hashlib.sha256(f"conversation:{session_token}".encode()).hexdigest()[:32]


def _publish_quietly(topic: str, key: int, payload: dict) -> bool:
    """Memory work must never break the chat: if the event cannot be queued, log it and carry on."""
    try:
        publish(topic, key, payload)
        return True
    except Exception as exc:  # noqa: BLE001 - broker down, or (in-process mode) the model unreachable
        log.warning("could not queue %s for student %s: %s", topic, key, exc)
        return False


def _end_session(student_id: int, messages: list, session: str | None) -> None:
    """The session's conversation is discarded by the caller; first send the student's OWN messages to be learned
    from. The assistant's replies and tool results are left out on purpose: they contain third-party job and event
    text, which must never become facts about the student."""
    said = [m["content"] for m in messages
            if m.get("role") == "user" and m.get("content") and not m["content"].startswith("[System notice]")]
    if said:
        _publish_quietly(topics.MEMORY_LEARN, student_id,
                         {"student_id": student_id, "session_id": session or str(uuid.uuid4()), "messages": said[-30:]})


def _format_memory(db: Database, student_id: int) -> str:
    info = memory.memory_info(db, student_id)
    entries = info["entries"]
    if not entries:
        return ("I haven't learned anything about you yet. When a conversation ends (/new, or your next login) I note "
                "lasting facts from what you said, such as preferences, goals and skills.")
    when = info["consolidated_at"].strftime("%Y-%m-%d %H:%M UTC") if info["consolidated_at"] else "never"
    lines = [f"**What I remember about you** ({len(entries)} entries, last consolidated {when}):"]
    lines += [f"{n}. {memory.format_entry(e)}" for n, e in enumerate(entries, 1)]
    lines.append("Commands: /memory rules · /memory consolidate · /new")
    return "\n".join(lines)


def _command(db: Database, student_id: int, words: list[str], row: dict) -> tuple[str, list, dict | None]:
    """Answer a chat command without the model. Returns (reply, conversation to store, pending to store)."""
    name, arg = words[0].lower(), (words[1].lower() if len(words) > 1 else "")
    messages, pending = row["messages"], row["pending"]
    if name == "/memory" and arg in ("", "show", "list"):
        return _format_memory(db, student_id), messages, pending
    if name == "/memory" and arg == "rules":
        rules = memory.load_rules(db)
        return "\n".join(["**Rules I always follow:**"] + [f"{n}. {r}" for n, r in enumerate(rules, 1)]), messages, pending
    if name == "/memory" and arg == "consolidate":
        if not memory.load_entries(db, student_id):
            return "There is nothing to consolidate yet.", messages, pending
        queued = _publish_quietly(topics.MEMORY_CONSOLIDATE, student_id, {"student_id": student_id, "reason": "command"})
        return ("Consolidation queued: I'm merging duplicates and resolving contradictions in the background. "
                "Type /memory in a minute to see the result." if queued else
                "Sorry, I couldn't start the consolidation right now. Please try again later."), messages, pending
    if name == "/new":
        _end_session(student_id, messages, row.get("session"))
        return "Started a new conversation. I'll add anything worth remembering from the last one to your memory.", [], None
    return "Unknown command. Try /memory, /memory rules, /memory consolidate or /new.", messages, pending


def learn_memory(db: Database, payload: dict, event: Event | None = None) -> None:
    """Memory worker, topic p05.memory.learn: learn from one ended session, then consolidate if memory got big."""
    student_id = int(payload["student_id"])
    entries = memory.learn_from_messages(list(payload.get("messages") or []))
    if entries:
        memory.append_entries(db, student_id, entries, str(payload.get("session_id")))
    if len(memory.load_entries(db, student_id)) >= memory.AUTO_CONSOLIDATE_AT:
        memory.run_consolidation(db, student_id, reason="auto", event_id=event and event.event_id,
                                 trace_id=event and event.trace_id)


def consolidate_memory(db: Database, payload: dict, event: Event | None = None) -> None:
    """Memory worker, topic p05.memory.consolidate."""
    memory.run_consolidation(db, int(payload["student_id"]), reason=str(payload.get("reason", "manual")),
                             event_id=event and event.event_id, trace_id=event and event.trace_id)
