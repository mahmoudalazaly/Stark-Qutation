"""Order, BOM item, and stage-tracking models."""
import enum
from datetime import datetime
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey, Text, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class OrderStatus(str, enum.Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


# Five fixed workflow stages, in order
STAGE_KEYS = ["bom", "send_offer", "approval", "delivery", "invoice"]


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Mandatory order info
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    client_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    client_attention_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    client_attention_email: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    client_address: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    client_city: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    # Pricing currency for this order. "EGP" (Egyptian pound) or "USD" (US dollar).
    # Applied to both internal cost tracking and to all money figures shown in
    # the generated quotation offer.
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EGP")

    # Aggregate status. See comment in User.role re: values_callable — we must
    # send the enum `.value` ("in_progress") not `.name` ("IN_PROGRESS").
    status: Mapped[OrderStatus] = mapped_column(
        SAEnum(
            OrderStatus,
            name="order_status",
            values_callable=lambda e: [m.value for m in e],
            create_type=False,
        ),
        nullable=False,
        default=OrderStatus.IN_PROGRESS,
    )

    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    bom_items: Mapped[list["BOMItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="BOMItem.position"
    )
    stages: Mapped[list["OrderStage"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="OrderStage.position"
    )
    quotations: Mapped[list["Quotation"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class BOMItem(Base):
    __tablename__ = "bom_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Fields matching the BOM Template.xlsx columns
    #   ITEM | Part Number | Description | QTY | Unit Price (Our Cost) |
    #   Total (Our Cost) | Unit Price (End User) | Total (End User) |
    #   VAT Status | Supplier Name
    #
    # Notes:
    #  - `unit_cost` is our internal cost (not shown in the quotation)
    #  - `unit_price` is the End User price — this is what appears in the
    #    quotation offer
    #  - `vat_status` is either "inclusive" or "exclusive" — whether the
    #    stored `unit_cost` / `unit_price` already include the 14% VAT.
    #    The quotation generator normalizes totals per-line using this flag.
    #  - `supplier` is mandatory per company policy (procurement source of truth)
    item: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    part_number: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    qty: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    supplier: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)   # end-user price
    vat_status: Mapped[str] = mapped_column(String(16), nullable=False, default="exclusive")  # "inclusive" | "exclusive"
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    order: Mapped["Order"] = relationship(back_populates="bom_items")


class OrderStage(Base):
    __tablename__ = "order_stages"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)

    # One of: bom, send_offer, approval, delivery, invoice
    stage_key: Mapped[str] = mapped_column(String(32), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    order: Mapped["Order"] = relationship(back_populates="stages")
