"""
AI assistant chat endpoint -- STUB.

Part B replaces the body of chat() with the hand-built agent loop (model
client + tools). Until then it returns a fixed reply so the chat UI on the
student dashboard can be built and tested end to end.

Requires a logged-in student, matching the rest of the student-side API.
"""
from fastapi import APIRouter, Depends

from auth import get_current_student
from models import Student
from schemas import AssistantChatRequest, AssistantChatResponse

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantChatResponse)
def chat(payload: AssistantChatRequest, student: Student = Depends(get_current_student)):
    return {
        "reply": (
            "The AI assistant isn't connected yet. This chat box is wired up "
            "and ready -- the assistant itself arrives with Part B."
        )
    }
