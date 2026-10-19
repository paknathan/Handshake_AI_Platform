"""
AI assistant chat endpoint -- STUB.

Part B replaces the body of chat() with the hand-built agent loop (model
client + tools). Until then it returns a fixed reply so the chat UI on the
student dashboard can be built and tested end to end.

Requires a logged-in student, matching the rest of the student-side API.
"""
from fastapi import APIRouter, Depends, Request, HTTPException
from agent import run_assistant
from auth import get_current_student
from models import Student
from schemas import AssistantChatRequest, AssistantChatResponse

router = APIRouter(prefix="/assistant", tags=["assistant"])
_conversations = {} # student_id -> list of messages (simple in-memory)


@router.post("/chat", response_model=AssistantChatResponse)
def chat(payload: AssistantChatRequest, student: Student = Depends(get_current_student)):
    student_id = student
    conversation = _conversations.setDefault(student_id, [])
    reply = run_assistant(payload.message, conversation, student_id)
    return {
        "reply": reply  
    }
