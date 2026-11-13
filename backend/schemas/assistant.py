"""AI assistant chat and the confirmation answer for state-changing actions."""
from pydantic import BaseModel, Field


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class PendingAction(BaseModel):
    tool_name: str
    arguments: dict


class TokenUsage(BaseModel):
    """Token use of the conversation (Part 6): what the last model call used, against the context window."""
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    context_tokens: int
    context_window: int
    context_percent: float
    warning: bool  # above 70 %: the chat tells the student, and suggests /compact
    turn_prompt_tokens: int | None = None  # all model calls of the last turn
    turn_completion_tokens: int | None = None
    model_calls: int | None = None
    reported_by_model: bool = True  # False: estimated (about 4 characters per token)


class AssistantChatResponse(BaseModel):
    reply: str
    pending_action: PendingAction | None = None  # set when the student must Approve / Decline
    usage: TokenUsage | None = None
    trace_id: str | None = None  # also sent as the X-Trace-Id header; finds the request in every service's logs


class AssistantConfirmRequest(BaseModel):
    approved: bool


class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    text: str


class AssistantConversationOut(BaseModel):
    """The current conversation as the chat panel shows it (no tool calls or tool results), so the frontend can rebuild
    the thread after a page reload."""
    messages: list[ChatMessage]
    pending_action: PendingAction | None = None
    usage: TokenUsage | None = None
