"""
AI assistant endpoints (assistant-svc). Both need a logged-in student.

POST /assistant/chat     send a message; the reply may carry a pending_action that
                         the student must approve or decline (state-changing tools)
POST /assistant/confirm  answer that question
GET  /assistant/conversation  the current thread as the chat shows it (the frontend reloads it after a refresh)
"""
from fastapi import APIRouter, Depends, Request
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_student, session_token
from models import Student
from schemas import AssistantChatRequest, AssistantChatResponse, AssistantConfirmRequest, AssistantConversationOut
from services import assistant_service

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantChatResponse)
def chat(payload: AssistantChatRequest, request: Request, student: Student = Depends(get_current_student), db: Database = Depends(get_db)):
    return assistant_service.chat(db, student.id, payload.message, session_token(request))


@router.post("/confirm", response_model=AssistantChatResponse)
def confirm(payload: AssistantConfirmRequest, request: Request, student: Student = Depends(get_current_student), db: Database = Depends(get_db)):
    return assistant_service.confirm(db, student.id, payload.approved, session_token(request))


@router.get("/conversation", response_model=AssistantConversationOut)
def conversation(student: Student = Depends(get_current_student), db: Database = Depends(get_db)):
    return assistant_service.conversation(db, student.id)
