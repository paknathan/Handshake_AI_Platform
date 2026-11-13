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
    /compact             summarize the conversation so far to free up context (also automatic at 60 %)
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
from contextlib import contextmanager
from datetime import timedelta

from pymongo import ReturnDocument
from pymongo.database import Database

from core import db as store
from assistant import compaction, memory, tracing
from assistant.agent import RunStats, export_pending, restore_pending, resume_assistant, run_assistant
from assistant.compaction import COMPACT_AT_PERCENT
from assistant.model_client import CONTEXT_WINDOW
from assistant.tracing import Trace
from assistant.platform import get_platform, reset_session, use_session
from assistant.confirmation import reset_approver, use_approver, web_approver
from core.exceptions import BadRequestError
from core.redaction import redact
from core.tracing import current_trace_id, get_trace_id, log_event, new_trace_id
from messaging import topics
from messaging.bus import publish
from messaging.events import Event

log = logging.getLogger("assistant")

LEASE = timedelta(seconds=180)  # longer than the slowest model answer; frees itself if a worker dies
WARN_AT_PERCENT = 70  # the chat shows a warning above this much of the context window (Part 6)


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
             session: str | None = None, usage: dict | None = None) -> None:
    changes = {"lease_until": None}
    if save:
        changes.update(messages=messages, pending=pending, updated_at=store.utcnow(), usage=usage)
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


# ---------------------------------------------------------------- one traced request (Part 6)

@contextmanager
def _traced(db: Database, student_id: int, kind: str, message: str):
    """Run one assistant request inside a trace. The trace id is the HTTP request's (set by the middleware from
    X-Trace-Id) or a new one; it is set for everything the request does, and the trace (time per stage, status) is
    stored in `traces` whatever happens, including when the request fails."""
    trace_id = get_trace_id() or new_trace_id()
    id_token = current_trace_id.set(trace_id)
    trace = Trace(trace_id, student_id, kind, redact(message))
    trace_token = tracing.current.set(trace)
    try:
        yield trace
    except Exception as exc:
        trace.fail(f"{type(exc).__name__}: {exc}")
        raise
    finally:
        tracing.current.reset(trace_token)
        doc = trace.finish()
        try:
            db.traces.insert_one(doc)
        except Exception as exc:  # noqa: BLE001 - tracing must never break the request
            log.warning("could not store trace %s: %s", trace_id, exc)
        log_event(log, "assistant_request", kind=kind, status=doc["status"], error=doc["error"],
                  total_ms=doc["total_ms"], stages=doc["stages"])
        current_trace_id.reset(id_token)


def _usage(stats: RunStats, previous: dict | None) -> dict | None:
    """Token use of the turn (Part 6, token tracking). The context in use is the LAST model call's prompt plus its
    completion: that is what the next call starts from. Ollama's counts are used; our estimate is the floor, because
    Ollama reports fewer prompt tokens when it reuses a cached prompt prefix. Without a model call, keep the old figure."""
    if not stats.model_calls:
        return previous
    last = stats.model_calls[-1]
    prompt = max(last["prompt_tokens"] or 0, last["estimated_prompt_tokens"])
    completion = last["completion_tokens"] if last["completion_tokens"] is not None else last["estimated_completion_tokens"]
    context = prompt + completion
    percent = round(100 * context / CONTEXT_WINDOW, 1)
    return {
        "prompt_tokens": prompt, "completion_tokens": completion, "context_tokens": context,
        "context_window": CONTEXT_WINDOW, "context_percent": percent, "warning": percent > WARN_AT_PERCENT,
        "turn_prompt_tokens": sum(max(c["prompt_tokens"] or 0, c["estimated_prompt_tokens"]) for c in stats.model_calls),
        "turn_completion_tokens": sum(c["completion_tokens"] or c["estimated_completion_tokens"] for c in stats.model_calls),
        "model_calls": len(stats.model_calls), "reported_by_model": last["prompt_tokens"] is not None,
    }


def _record_turn(trace: Trace, stats: RunStats, usage: dict | None) -> None:
    trace.extra.update(model_calls=len(stats.model_calls), iterations=stats.iterations,
                       tools=[r["name"] for r in stats.tool_runs], tool_retries=sum(r["retries"] for r in stats.tool_runs),
                       repairs=stats.repairs_attempted, redactions=stats.redactions,
                       tokens={"prompt": (usage or {}).get("turn_prompt_tokens"),
                               "completion": (usage or {}).get("turn_completion_tokens"),
                               "context_percent": (usage or {}).get("context_percent")})
    if stats.timed_out:
        trace.fail("timed out (Guardrail 7: the turn's deadline passed)")
    elif stats.model_error:
        trace.fail(f"model unavailable: {stats.model_error}")


def chat(db: Database, student_id: int, message: str, session_token: str | None = None) -> dict:
    """Answer one chat message. Take the student's stored conversation (and refuse if a confirmation is still
    waiting), run the assistant loop, then store the new messages and any pending confirmation. The lease is
    released whatever happens, so a failed request can never leave the conversation locked.
    """
    with _traced(db, student_id, "chat", message) as trace:
        with trace.span("database", "load conversation"):
            row = _acquire(db, student_id)
        saved = False
        try:
            session = _session_marker(session_token)
            if session and row.get("session") and row["session"] != session:
                # The student logged in again: the old conversation (layer 3) ends here.
                _end_session(student_id, row["messages"], row["session"])
                row["messages"], row["pending"], row["usage"] = [], None, None
            command = message.strip().split()
            if command and command[0].startswith("/"):
                reply, messages, pending_kept = _command(db, student_id, command, row)
                with trace.span("database", "save conversation"):
                    _release(db, student_id, messages, pending_kept, save=True, session=session, usage=row.get("usage"))
                saved = True
                return {"reply": reply, "pending_action": _pending_action(pending_kept), "usage": row.get("usage"),
                        "trace_id": trace.trace_id}
            if row["pending"]:
                raise BadRequestError("Please approve or decline the pending action first.")
            notice = ""
            if (row.get("usage") or {}).get("context_percent", 0) >= COMPACT_AT_PERCENT and len(row["messages"]) >= 4:
                result = _compact(db, student_id, row, reason="auto")  # Part 6: compaction above the threshold
                if result:
                    notice = (f"(I summarized our earlier conversation to stay within my context window: about "
                              f"{result['before_tokens']:,} → {result['after_tokens']:,} tokens.)\n\n")
            conversation, pending = row["messages"], {}
            with trace.span("database", "memory context"):
                context = memory.build_context(db, student_id, message)
            stats = RunStats()
            token, session_ctx = use_approver(web_approver), use_session(session_token)
            try:
                reply = run_assistant(message, conversation, student_id=student_id, pending=pending, memory_context=context,
                                      stats=stats)
            finally:
                reset_approver(token)
                reset_session(session_ctx)
            usage = _usage(stats, row.get("usage"))
            _record_turn(trace, stats, usage)
            stored = export_pending(pending) if pending else None
            with trace.span("database", "save conversation"):
                _release(db, student_id, conversation, stored, save=True, session=session, usage=usage)
            saved = True
            return {"reply": notice + reply, "pending_action": _pending_action(stored), "usage": usage,
                    "trace_id": trace.trace_id}
        finally:
            if not saved:
                _release(db, student_id)


def conversation(db: Database, student_id: int) -> dict:
    """The thread as the chat panel shows it: the student's messages and the assistant's text answers. Tool calls,
    tool results (third-party data) and the agent's own [System notice] repair prompts are left out; a compaction
    summary is shown as a note from the assistant."""
    row = db.conversations.find_one({"_id": student_id}) or {}
    shown = []
    for m in row.get("messages", []):
        if compaction.is_summary(m):
            shown.append({"role": "assistant", "text": "Earlier messages were summarized to free up context:\n"
                                                      + m["content"][len(compaction.SUMMARY_PREFIX):]})
        elif (m.get("role") in ("user", "assistant") and m.get("content") and not m.get("tool_calls")
              and not m["content"].startswith("[System notice]") and m["content"] != compaction.ACK):
            shown.append({"role": m["role"], "text": m["content"]})
    return {"messages": shown, "pending_action": _pending_action(row.get("pending")), "usage": row.get("usage")}


def confirm(db: Database, student_id: int, approved: bool, session_token: str | None = None) -> dict:
    """The student's Approve / Decline answer to a paused action: rebuild the paused turn from what was stored,
    let the assistant continue, and store the result (which may pause again if there is another gated action).
    """
    with _traced(db, student_id, "confirm", "approve" if approved else "decline") as trace:
        with trace.span("database", "load conversation"):
            row = _acquire(db, student_id)
        saved = False
        try:
            if not row["pending"]:
                raise BadRequestError("There is no pending action to confirm.")
            conversation = row["messages"]
            with trace.span("database", "memory context"):
                context = memory.build_context(db, student_id, row["pending"].get("user_message", ""))
            pending = restore_pending(row["pending"], conversation, student_id, memory_context=context)
            stats = RunStats()
            token, session = use_approver(web_approver), use_session(session_token)
            try:
                reply = resume_assistant(approved, conversation, pending, student_id=student_id, stats=stats)
            finally:
                reset_approver(token)
                reset_session(session)
            usage = _usage(stats, row.get("usage"))
            _record_turn(trace, stats, usage)
            stored = export_pending(pending) if pending else None
            with trace.span("database", "save conversation"):
                _release(db, student_id, conversation, stored, save=True, usage=usage)
            saved = True
            return {"reply": reply, "pending_action": _pending_action(stored), "usage": usage, "trace_id": trace.trace_id}
        finally:
            if not saved:
                _release(db, student_id)


def _compact(db: Database, student_id: int, row: dict, reason: str) -> dict | None:
    """Replace the stored history with a summary (Part 6). Changes row["messages"] and row["usage"] in place, and
    records the before / after token counts in `compactions`. Returns None (history kept) if the model fails."""
    try:
        result = compaction.compact(row["messages"])
    except Exception as exc:  # noqa: BLE001 - keep the full history rather than lose it
        log.warning("compaction failed for student %s: %s", student_id, exc)
        return None
    row["messages"] = result["messages"]
    percent = round(100 * result["after_tokens"] / CONTEXT_WINDOW, 1)
    row["usage"] = {"prompt_tokens": result["after_tokens"], "completion_tokens": 0, "context_tokens": result["after_tokens"],
                    "context_window": CONTEXT_WINDOW, "context_percent": percent, "warning": percent > WARN_AT_PERCENT,
                    "reported_by_model": False}
    db.compactions.insert_one({"student_id": student_id, "at": store.utcnow(), "reason": reason, "trace_id": get_trace_id(),
                               **{k: result[k] for k in ("before_tokens", "after_tokens", "before_messages",
                                                         "after_messages", "summary")}})
    return result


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
            if m.get("role") == "user" and m.get("content") and not m["content"].startswith("[System notice]")
            and not compaction.is_summary(m)]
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
    lines.append("Commands: /memory rules · /memory consolidate · /compact · /new")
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
    if name == "/compact":
        if len(messages) < 2:
            return "There is nothing to compact yet.", messages, pending
        result = _compact(db, student_id, row, reason="command")
        if result is None:
            return "Sorry, I couldn't summarize the conversation right now; it is unchanged.", messages, pending
        return (f"**Compacted the conversation:** {result['before_messages']} messages (about {result['before_tokens']:,} "
                f"tokens) → {result['after_messages']} (about {result['after_tokens']:,} tokens). I kept this summary, so "
                f"you can still ask about anything from earlier:\n\n{result['summary']}"), row["messages"], pending
    if name == "/new":
        _end_session(student_id, messages, row.get("session"))
        return "Started a new conversation. I'll add anything worth remembering from the last one to your memory.", [], None
    return "Unknown command. Try /memory, /memory rules, /memory consolidate, /compact or /new.", messages, pending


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
