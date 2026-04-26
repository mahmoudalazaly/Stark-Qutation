"""User model — role is an FK to the `roles` table (v1.4).

The legacy `user_role` Postgres enum has been removed. The old values
(`admin`, `procurement`, `sales`) now live as rows in the `roles` table
with `is_system=True` — they can be renamed or have their permission set
edited, but not deleted. Admins can add new roles beyond the built-in three.
"""
import enum
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class UserRole(str, enum.Enum):
    """Legacy enum kept for backwards-compat in code paths that still use the
    three canonical keys. New code should query `User.role_rel.key` directly
    or check permissions via `require_permission`.
    """
    ADMIN = "admin"
    PROCUREMENT = "procurement"
    SALES = "sales"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    hashed_password: Mapped[str | None] = mapped_column(String(255), nullable=True)  # null for M365-only users

    # Role is now a FK to the roles table (v1.4). The old postgres enum is gone.
    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    role_rel: Mapped["Role"] = relationship(back_populates="users", lazy="joined")

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_m365: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # ── Convenience accessors ────────────────────────────────────────────
    @property
    def role(self) -> UserRole | None:
        """Backwards-compat: map the linked role's key onto UserRole.

        Returns None for custom roles that don't correspond to one of the
        three legacy keys; callers checking arbitrary custom roles should use
        `role_rel.key` or `has_permission()` instead.
        """
        if not self.role_rel:
            return None
        try:
            return UserRole(self.role_rel.key)
        except ValueError:
            return None

    @property
    def is_admin(self) -> bool:
        return bool(self.role_rel and self.role_rel.is_admin)

    def has_permission(self, permission_key: str) -> bool:
        if not self.role_rel:
            return False
        if self.role_rel.is_admin:
            return True
        return permission_key in self.role_rel.permission_keys
