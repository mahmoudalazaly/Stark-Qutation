"""Sequence counter for quotation numbers.
   Starts at 1001 and increments per quotation (never resets per year).
"""
from sqlalchemy import Integer
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class QuotationCounter(Base):
    __tablename__ = "quotation_counter"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    next_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1001)
