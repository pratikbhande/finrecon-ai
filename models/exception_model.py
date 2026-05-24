from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class ExceptionType(str, Enum):
    AMOUNT_MISMATCH = "amount_mismatch"
    MISSING_RECORD = "missing_record"
    DUPLICATE_PAYMENT = "duplicate_payment"
    TIMING_DIFFERENCE = "timing_difference"
    CURRENCY_MISMATCH = "currency_mismatch"


class ReconciliationException(BaseModel):
    id: str = Field(description="Unique exception identifier")
    type: ExceptionType | None = None
    invoice_id: str
    invoice_amount: float
    payment_amount: float
    currency: str = "INR"
    vendor_id: str
    vendor_name: str
    invoice_date: str
    payment_date: str
    payment_terms: str | None = None
    transaction_ref: str
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict = Field(default_factory=dict)
