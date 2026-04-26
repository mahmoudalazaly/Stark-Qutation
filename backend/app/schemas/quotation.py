from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class QuotationCreate(BaseModel):
    """Sales employee submits this to generate a quotation for an order."""
    payment_terms:    str = Field(..., description="Chosen payment terms (one of the admin-configured choices)")
    currency_pricing: str
    vat:              str
    delivery_timeline:str
    validity:         str
    warranty_support: str


class QuotationRead(BaseModel):
    id: int
    order_id: int
    number: int
    year: int
    reference: str
    subject: str
    payment_terms: str
    currency_pricing: str
    vat: str
    delivery_timeline: str
    validity: str
    warranty_support: str
    subtotal: float
    vat_amount: float
    grand_total: float
    filename: str
    email_log: list
    created_at: datetime

    class Config:
        from_attributes = True


class TermsChoicesOut(BaseModel):
    payment_terms: list[str]
    currency_pricing: list[str]
    vat: list[str]
    delivery_timeline: list[str]
    validity: list[str]
    warranty_support: list[str]


class QuotationSendIn(BaseModel):
    to: list[str]
    cc: list[str] = []
    subject: Optional[str] = None
    body_html: str
    # v1.4: when true, the Bank Details block is appended to the signature
    # (useful for invoices/payment reminders — off by default).
    include_bank_details: bool = False
