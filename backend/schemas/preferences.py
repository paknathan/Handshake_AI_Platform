"""A student's saved job and event preferences."""
from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, StrictBool, field_validator
from models import JobCategory


MAX_PREF_ITEMS = 10      # per list
MAX_PREF_ITEM_LEN = 80   # per item


def _clean_text_list(values):
    """Trim each item, drop blanks, remove case-insensitive duplicates (keeping
    the first spelling and the original order), and enforce the size limits."""
    out, seen = [], set()
    for raw in values:
        item = raw.strip()
        if not item:
            continue
        if len(item) > MAX_PREF_ITEM_LEN:
            raise ValueError(f"each item must be at most {MAX_PREF_ITEM_LEN} characters")
        key = item.casefold()
        if key not in seen:
            seen.add(key)
            out.append(item)
    if len(out) > MAX_PREF_ITEMS:
        raise ValueError(f"at most {MAX_PREF_ITEMS} items allowed")
    return out


class PreferencesIn(BaseModel):
    """A student's complete set of preferences. PUT replaces everything, so any
    field left out is reset to empty. An empty list / null means "no preference"."""
    job_categories: list[JobCategory] = []
    job_cities: list[str] = []
    job_keywords: list[str] = []
    # Column is NUMERIC(10, 2): at most 8 digits before the decimal point.
    min_salary: Optional[Decimal] = Field(None, ge=0, le=Decimal("99999999.99"), max_digits=10, decimal_places=2)
    remote_ok: Optional[StrictBool] = None   # true / false / null (= no preference)
    event_cities: list[str] = []
    event_keywords: list[str] = []

    @field_validator("job_categories", "job_cities", "job_keywords", "event_cities", "event_keywords", mode="before")
    @classmethod
    def null_means_empty(cls, v):
        return [] if v is None else v

    @field_validator("job_cities", "job_keywords", "event_cities", "event_keywords")
    @classmethod
    def clean_text_lists(cls, v):
        return _clean_text_list(v)

    @field_validator("job_categories")
    @classmethod
    def dedupe_categories(cls, v):
        return list(dict.fromkeys(v))


class PreferencesOut(BaseModel):
    """What the API returns. has_preferences is false when nothing is saved
    (including when every field is empty), so a caller can say so plainly."""
    has_preferences: bool
    job_categories: list[str]
    job_cities: list[str]
    job_keywords: list[str]
    min_salary: Optional[Decimal] = None
    remote_ok: Optional[bool] = None
    event_cities: list[str]
    event_keywords: list[str]
    updated_at: Optional[datetime] = None
