"""Admin-editable application settings stored as key/value JSON rows.

Examples of keys:
  - terms_choices            : dict of {payment_terms: [choices], ...}
  - bom_columns              : list of column definitions for the BOM grid
  - quotation_template_name  : filename of the currently active Word template
  - vat_rate                 : float
  - email_default_subject    : str
  - email_default_body       : str
"""
from datetime import datetime
from sqlalchemy import String, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[dict | list | str | float | int | bool | None] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
