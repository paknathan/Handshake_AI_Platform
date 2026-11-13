# Assistant guardrails, context management and tracing (Lab 2, Part 6)

The code lives in `backend/assistant/` (`agent.py`, `tools.py`, `compaction.py`, `tracing.py`) and in
`backend/core/` (`tracing.py`, `redaction.py`). The guardrails are tested twice:
- by `backend/tests/test_agent.py` and `test_tokens_tracing_guardrails.py`;
- by the harness, `make harness` → `docs/lab2/evidence/agent_harness.jsonl` and `agent_harness_summary.md`.

## The eight guardrails

| # | Guardrail | How | Harness case |
|---|---|---|---|
| 1 | Tool allowlist | `agent.validate_call` rejects any name not in `TOOL_SCHEMAS`, and `_execute` runs only names in `TOOL_REGISTRY`. A rejected call goes back to the model once with the list of valid tools. | `unknown_tool` |
| 2 | Schema validation | Before anything runs, every call is checked against its JSON schema: unknown parameters, wrong types and missing required parameters are rejected, with one repair prompt that names the problem. | `malformed_arguments` |
| 3 | Authorization | The assistant endpoints need a logged-in student. `student_id` is injected by the loop and is not in any schema, so the model cannot choose whose data to read. Tools that read or change the student's own data (`PERSONAL_TOOLS`) refuse to run without a login. Over HTTP the student's own session cookie is forwarded, so job-svc, event-svc and student-svc check authentication and ownership again. | `not_logged_in` |
| 4 | Read/write control | Read-only tools run at once. `save_job_or_event` (saving a job or registering for an event) waits for Approve or Decline in the chat (`confirmation.py`). A decline is final for the turn: a retry is cancelled without asking again. | `write_accepted`, `write_declined` |
| 5 | Prompt-injection defense | Every tool result, and the learned memory, is wrapped in `<untrusted_database_record>` (memory: `<student_memory>`) tags and labelled as data. The system prompt has a security rule, and text that reads like an instruction is removed, with a note to the model. | `injection_without_defense`, `injection_with_defense` |
| 6 | Privacy and secrets | `core/redaction.py` removes passwords, tokens, API keys, JWTs, database passwords and our session cookie from tool results (before the model sees them), from replies, from compaction summaries and from the JSON logs. No tool can read another student, and memory refuses to store emails, long numbers or secrets. | `secret_redaction` |
| 7 | Bounded execution | At most `MAX_ITERATIONS` (6) model calls and `MAX_REPAIRS` (1) repair per message. The whole turn has a 170 s deadline, below the conversation's 180 s lease, and each model call gets only the time left. A recoverable tool failure (a service or the database briefly unreachable) is retried exactly once in `tools._platform`. | `iteration_ceiling`, `timeout`, `recovery_retry` |
| 8 | Reliable answers | Tools return plain no-match messages, and the prompt forbids inventing jobs, events or companies. A job or event question answered without a search is sent back once (`text_instead_of_tool`). With learned memory, "Let me search" without a search is caught too. | `no_match`, `history_follow_up` |

## Token tracking

`OllamaModelClient` sets `num_ctx` explicitly (8192, env `OLLAMA_NUM_CTX`). For every call it reports Ollama's
`prompt_eval_count` and `eval_count` and the model's own `total_duration`.

The agent records those counts for each call, plus an estimate (about 4 characters per token). The estimate is a
floor, because Ollama reports fewer prompt tokens when it reuses a cached prompt prefix.

The service turns these into `usage` on every reply, and stores it with the conversation:
- context tokens: the last call's prompt plus its completion;
- context window;
- percentage;
- `warning` above 70%.

The chat panel shows "Context: N / 8,192 tokens (x%)" with a bar, and a warning that suggests `/compact`.

## Compaction

Above 60% of the window (before the next message), or on `/compact`, `compaction.compact()` asks the model for a
summary with fixed headings:
- student preferences;
- jobs discussed (with IDs);
- companies;
- events;
- applications, saved jobs and registrations;
- the current request.

The stored history becomes that summary plus one short acknowledgement. The before/after token counts and the summary
are stored in `compactions` and shown to the student. If the model fails, the history is kept unchanged.

A question about the conversation itself ("which job did we discuss?") is answered from the history or summary; it
does not force a new search. `scripts/compaction_demo.py` (`make compaction-demo`) fills a conversation, compacts it,
and checks recall of a job read in detail before the compaction.

## Tracing

One trace id per request (`core/tracing.py`):
- the HTTP middleware in `apps/factory.py` takes `X-Trace-Id` from the caller, or creates one, and returns it;
- the assistant forwards it to the services it calls;
- `messaging.events` puts it in every Kafka event published meanwhile;
- the consumer sets it again while a worker handles the event;
- `log_event()` writes it into every JSON log line.

So `docker compose logs | grep <trace_id>` follows one request through the gateway, the assistant, the downstream
services and the workers.

The assistant stores one document per request in `traces` (kept 14 days). It holds the total, the time per stage and
every span, plus the status, with the reason when it failed:
- `queue_wait`: a model call's wall time minus the model's own time;
- `model_inference`;
- `tool_execution`;
- `database`;
- `other`.

`scripts/trace_50.py` (`make trace-50`) sends 50 requests and reports, per stage, the mean, p50, p95 and share of the
total, and which stage dominates. It also prints one successful trace and any failed one.
