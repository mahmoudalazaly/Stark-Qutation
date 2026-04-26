"""Quotation model — one row per generated quotation document."""
from datetime import datetime
from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Quotation(Base):
    __tablename__ = "quotations"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)

    # Quotation number: ST-QO-XXXX-YYYY
    number: Mapped[int] = mapped_column(Integer, nullable=False, index=True)   # XXXX (>= 1001)
    year: Mapped[int] = mapped_column(Integer, nullable=False)                 # YYYY
    reference: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)  # e.g. ST-QO-1001-2026

    subject: Mapped[str] = mapped_column(String(255), nullable=False)

    # Terms & conditions chosen by Sales at submission
    payment_terms: Mapped[str] = mapped_column(Text, nullable=False, default="")
    currency_pricing: Mapped[str] = mapped_column(Text, nullable=False, default="")
    vat: Mapped[str] = mapped_column(Text, nullable=False, default="")
    delivery_timeline: Mapped[str] = mapped_column(Text, nullable=False, default="")
    validity: Mapped[str] = mapped_column(Text, nullable=False, default="")
    warranty_support: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Snapshot of computed totals at generation time
    subtotal: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    vat_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    grand_total: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # File storage
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)

    # Email send history (stored as list of dicts)
    email_log: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    order = relationship("Order", back_populates="quotations")
