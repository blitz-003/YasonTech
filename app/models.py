import re
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class Item(BaseModel):
    description: str
    # FEAT-3: every amount must be finite and greater than 0.
    amount: float = Field(gt=0, allow_inf_nan=False)


class ApplicationRequest(BaseModel):
    applicant_name: str
    address: Optional[str] = None
    application_date: str  # ISO format: YYYY-MM-DD
    is_priority: bool = False
    remarks: Optional[str] = None
    reference_number: Optional[str] = None
    currency: str = "BDT"
    # FEAT-3: a document must contain at least one item.
    items: List[Item] = Field(min_length=1)

    @field_validator("application_date")
    @classmethod
    def _valid_application_date(cls, value: str) -> str:
        # FEAT-3: reject malformed, impossible, or future dates with a clear 422
        # instead of letting strptime raise ValueError -> HTTP 500 later.
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError("application_date must be in YYYY-MM-DD format")
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError("application_date must be a real date in YYYY-MM-DD format")
        if parsed > date.today():
            raise ValueError("application_date cannot be in the future")
        return value
