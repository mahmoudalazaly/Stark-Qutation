from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator
from app.models.order import OrderStatus


class BOMItemIn(BaseModel):
    item: str = ""
    part_number: str = ""
    description: str = ""
    qty: int = 1
    supplier: str = Field("", description="Supplier Name — mandatory per procurement policy")
    unit_cost: float = 0.0             # Our Cost (internal, not shown to client)
    unit_price: float = 0.0            # End User price (shown in quotation)
    vat_status: Literal["inclusive", "exclusive"] = "exclusive"
    notes: str = ""

    @field_validator("vat_status", mode="before")
    @classmethod
    def _normalize_vat(cls, v):
        if v is None:
            return "exclusive"
        s = str(v).strip().lower()
        if s in {"inclusive", "including", "including vat", "inc", "incl", "inclusive of vat"}:
            return "inclusive"
        if s in {"exclusive", "excluding", "excluding vat", "exc", "excl", "exclusive of vat"}:
            return "exclusive"
        return "exclusive"


class BOMItemRead(BOMItemIn):
    id: int
    position: int

    class Config:
        from_attributes = True


class StageRead(BaseModel):
    id: int
    stage_key: str
    position: int
    is_completed: bool
    completed_at: Optional[datetime] = None
    completed_by_id: Optional[int] = None

    class Config:
        from_attributes = True


class StageUpdate(BaseModel):
    is_completed: bool


class OrderBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    client_name: str = Field(..., min_length=1, max_length=255)
    client_attention_name: str = ""
    client_attention_email: str = ""
    client_address: str = ""
    client_city: str = ""
    currency: Literal["EGP", "USD"] = "EGP"


class OrderCreate(OrderBase):
    bom_items: list[BOMItemIn] = []


class OrderUpdate(BaseModel):
    name: Optional[str] = None
    client_name: Optional[str] = None
    client_attention_name: Optional[str] = None
    client_attention_email: Optional[str] = None
    client_address: Optional[str] = None
    client_city: Optional[str] = None
    currency: Optional[Literal["EGP", "USD"]] = None
    bom_items: Optional[list[BOMItemIn]] = None


class OrderListItem(BaseModel):
    id: int
    name: str
    client_name: str
    status: OrderStatus
    created_at: datetime
    updated_at: datetime
    stages_completed: int
    stages_total: int

    class Config:
        from_attributes = True


class OrderRead(OrderBase):
    id: int
    status: OrderStatus
    created_by_id: int
    created_at: datetime
    updated_at: datetime
    bom_items: list[BOMItemRead]
    stages: list[StageRead]
    # Forward ref to avoid circular import; resolved via model_rebuild() at end of file.
    quotations: list["QuotationRead"] = []

    class Config:
        from_attributes = True


# Resolve the forward reference to QuotationRead.
from app.schemas.quotation import QuotationRead  # noqa: E402
OrderRead.model_rebuild()
