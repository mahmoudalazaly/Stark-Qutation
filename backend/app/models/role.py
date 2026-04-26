"""Custom role + permission matrix.

Replaces the old 3-value `user_role` Postgres enum. Roles are stored as rows in
a `roles` table; each role has a set of permission keys granted to it through
the `role_permissions` join table. The legacy Admin / Procurement / Sales
roles are seeded as `is_system=True` (can be renamed but not deleted). Admins
can create additional roles and toggle each permission independently.

The `key` column is a stable slug (e.g. "admin", "sales", "field_engineer")
used by code paths that still want to check *by role*; any permission gate
on an endpoint should prefer `require_permission("...")` instead.
"""
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    # System roles are the three bootstrapped roles (admin / procurement / sales)
    # and can be renamed/re-permissioned but not deleted.
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # is_admin roles implicitly have every permission regardless of the
    # role_permissions rows — this is the "root" flag for the first admin.
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    permissions: Mapped[list["RolePermission"]] = relationship(
        back_populates="role", cascade="all, delete-orphan"
    )
    users: Mapped[list["User"]] = relationship(back_populates="role_rel")

    @property
    def permission_keys(self) -> set[str]:
        return {p.permission_key for p in self.permissions}


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (
        UniqueConstraint("role_id", "permission_key", name="uq_role_permission"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    permission_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    role: Mapped[Role] = relationship(back_populates="permissions")


# Canonical permission catalogue — extend this list to add new gates.
# Each entry: (key, label, group) — label/group are UI-only.
PERMISSION_CATALOGUE: list[tuple[str, str, str]] = [
    ("orders.view",           "View orders",                "Orders"),
    ("orders.create",         "Create orders",              "Orders"),
    ("orders.edit",           "Edit orders / BOM",          "Orders"),
    ("orders.delete",         "Delete orders",              "Orders"),
    ("stages.update",         "Update workflow stages",     "Orders"),
    ("quotation.generate",    "Generate quotation",         "Quotations"),
    ("quotation.download",    "Download quotation",         "Quotations"),
    ("quotation.regenerate",  "Regenerate quotation",       "Quotations"),
    ("quotation.send",        "Send quotation by email",    "Quotations"),
    ("admin.users",           "Manage users",               "Admin"),
    ("admin.roles",           "Manage roles & permissions", "Admin"),
    ("admin.settings",        "Edit settings & templates",  "Admin"),
]

PERMISSION_KEYS: set[str] = {key for key, _, _ in PERMISSION_CATALOGUE}


# Default permission matrix for the three system roles.
SYSTEM_ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin":       set(PERMISSION_KEYS),  # full access — also is_admin=True
    "procurement": {
        "orders.view", "orders.create", "orders.edit",
        "stages.update",
    },
    "sales": {
        "orders.view",
        "quotation.generate", "quotation.download",
        "quotation.regenerate", "quotation.send",
        "stages.update",
    },
}
