"""
Per-stage timing of one assistant request (Lab 2, Part 6, tracing). Each request gets a Trace with the request's
trace id (core/tracing.py). While the request runs, the agent loop and the service add timed spans to it:

    stage            what is measured
    queue_wait       time a model call waited before the model started on it (Ollama serves one request at a time;
                     wall-clock time of the call minus the model's own total_duration)
    model_inference  the model's own time for each call (Ollama's total_duration; the whole call for test doubles)
    tool_execution   each tool run, including its calls to the other services and their database work
    database         the assistant service's own MongoDB work (conversation, memory, rules)
    other            the rest (prompt building, validation, HTTP handling)

finish() returns the document stored in `traces`: the total, the time per stage, every span, and the status (ok or
error, with the reason). scripts/trace_50.py sends 50 requests and reports which stage dominates.
"""
import contextvars
import time
from contextlib import contextmanager, nullcontext

from core import db as store

STAGES = ("queue_wait", "model_inference", "tool_execution", "database", "other")


class Trace:
    def __init__(self, trace_id: str, student_id: int | None = None, kind: str = "chat", message: str = ""):
        self.trace_id, self.student_id, self.kind, self.message = trace_id, student_id, kind, message
        self.started = time.perf_counter()
        self.spans: list[dict] = []
        self.status, self.error = "ok", None
        self.extra: dict = {}

    def add(self, stage: str, name: str, ms: float) -> None:
        self.spans.append({"stage": stage, "name": name, "ms": round(ms, 1)})

    @contextmanager
    def span(self, stage: str, name: str):
        started = time.perf_counter()
        try:
            yield
        finally:
            self.add(stage, name, (time.perf_counter() - started) * 1000)

    def fail(self, reason: str) -> None:
        self.status, self.error = "error", reason

    def finish(self) -> dict:
        total = (time.perf_counter() - self.started) * 1000
        stages = {s: 0.0 for s in STAGES}
        for sp in self.spans:
            stages[sp["stage"]] = stages.get(sp["stage"], 0.0) + sp["ms"]
        stages["other"] = max(0.0, total - sum(v for k, v in stages.items() if k != "other"))
        return {"_id": self.trace_id, "trace_id": self.trace_id, "student_id": self.student_id, "kind": self.kind,
                "at": store.utcnow(), "status": self.status, "error": self.error, "total_ms": round(total, 1),
                "stages": {k: round(v, 1) for k, v in stages.items()}, "spans": self.spans,
                "message": self.message[:120], **self.extra}


current: contextvars.ContextVar[Trace | None] = contextvars.ContextVar("assistant_trace", default=None)


def span(stage: str, name: str):
    """Time a block into the current request's trace (a no-op outside a traced request, e.g. in the evals)."""
    trace = current.get()
    return trace.span(stage, name) if trace else nullcontext()


def record_model_call(wall_ms: float, model_ms: float | None, name: str = "model") -> None:
    """Split one model call into waiting and inference. Without the model's own timing it all counts as inference."""
    trace = current.get()
    if trace is None:
        return
    if model_ms is not None and model_ms <= wall_ms:
        trace.add("model_inference", name, model_ms)
        trace.add("queue_wait", name, wall_ms - model_ms)
    else:
        trace.add("model_inference", name, wall_ms)
