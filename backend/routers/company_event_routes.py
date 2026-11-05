"""A company's events and who registered (event-svc)."""
from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from core.db import get_db
from routers.dependencies import get_current_company
from models import Company
from schemas import CompanyEventOut, EventCreate, EventRegistrantOut
from services import company_service

router = APIRouter(prefix="/companies/me", tags=["company"])


# ---------- events ----------

@router.post("/events", response_model=CompanyEventOut, status_code=status.HTTP_201_CREATED)
def create_event(payload: EventCreate, company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return CompanyEventOut.from_event(company_service.create_event(db, company, payload), 0)


@router.get("/events", response_model=list[CompanyEventOut])
def list_my_events(company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return [CompanyEventOut.from_event(event, count) for event, count in company_service.list_events_with_counts(db, company.id)]


@router.get("/events/{event_id}/registrations", response_model=list[EventRegistrantOut])
def list_event_registrations(event_id: int, company: Company = Depends(get_current_company), db: Database = Depends(get_db)):
    return [EventRegistrantOut.from_registration(r) for r in company_service.list_event_registrations(db, company.id, event_id)]
