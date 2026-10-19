"""
AI assistant chat endpoint -- STUB. Part B replaces services/assistant_service.py
with the hand-built agent loop; this route (and the chat UI) won't need to change.
Requires a logged-in student, like the rest of the student-side API.
"""
from fastapi import APIRouter, Depends

from dependencies import get_current_student
from models import Student
from schemas import AssistantChatRequest, AssistantChatResponse
from services import assistant_service

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantChatResponse)
def chat(payload: AssistantChatRequest, student: Student = Depends(get_current_student)):
    return {"reply": assistant_service.reply(payload.message)}
