"""AI assistant chat and the confirmation answer for state-changing actions."""
from pydantic import BaseModel, Field


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class PendingAction(BaseModel):
    tool_name: str
    arguments: dict


class AssistantChatResponse(BaseModel):
    reply: str
    pending_action: PendingAction | None = None  # set when the student must Approve / Decline


class AssistantConfirmRequest(BaseModel):
    approved: bool
