"""
AI assistant chat endpoint -- wired to the hand-built agent loop (Part B).
Requires a logged-in student.
"""
from fastapi import APIRouter, Depends, Request

from dependencies import get_current_student
from models import Student
from schemas import AssistantChatRequest, AssistantChatResponse
from agent import run_assistant

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantChatResponse)
def chat(request: Request, payload: AssistantChatRequest, student: Student = Depends(get_current_student)):
    # Retrieve or initialize conversation history from the user's session
    conversation = request.session.setdefault("chat_conversation", [])
    
    # Run the agent loop with the logged-in student's ID
    reply = run_assistant(payload.message, conversation, student_id=student.id)
    
    # Save the updated conversation back to the session
    request.session["chat_conversation"] = conversation
    
    return {"reply": reply}