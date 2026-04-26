"""Role + permission administration (v1.4).

Admins (or any user with `admin.roles` permission) can:
  - List every role and its permission set
  - Create a new custom role
  - Rename / re-describe any role (including system roles)
  - Edit the permission matrix of any role
  - Delete a custom role (system roles cannot be deleted)

Plus a read-only `GET /admin/permissions` that returns the canonical catalogue
so the UI can render the matrix checkboxes.
"""
import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Role, RolePermission, User, PERMISSION_CATALOGUE, PERMISSION_KEYS
from app.schemas.role import (
    RoleRead, RoleCreate, RoleUpdate, PermissionCatalogueOut, PermissionItem,
)
from app.api.deps import require_permission, get_current_user

router = APIRouter(prefix="/admin", tags=["admin-roles"])

_SLUG_RE = re.compile(r"^[a-z0-9_\-]{2,64}$")


def _sync_permissions(db: Session, role: Role, permission_keys: list[str]) -> None:
    """Replace the role's permissions with `permission_keys`, validating each."""
    invalid = [k for k in permission_keys if k not in PERMISSION_KEYS]
    if invalid:
        raise HTTPException(status_code=422, detail=f"Unknown permission keys: {invalid}")
    # Clear existing
    db.query(RolePermission).filter(RolePermission.role_id == role.id).delete()
    # Insert new (dedupe)
    for pk in sorted(set(permission_keys)):
        db.add(RolePermission(role_id=role.id, permission_key=pk))


def _to_read(role: Role) -> RoleRead:
    return RoleRead(
        id=role.id,
        key=role.key,
        name=role.name,
        description=role.description or "",
        is_system=role.is_system,
        is_admin=role.is_admin,
        permissions=sorted(role.permission_keys),
        created_at=role.created_at,
    )


@router.get("/permissions", response_model=PermissionCatalogueOut)
def get_permissions(_user: User = Depends(get_current_user)):
    """Any authenticated user can read the catalogue (the UI uses it to label
    things); editing permissions still requires `admin.roles`.
    """
    return PermissionCatalogueOut(
        permissions=[
            PermissionItem(key=k, label=l, group=g)
            for (k, l, g) in PERMISSION_CATALOGUE
        ]
    )


@router.get("/roles", response_model=list[RoleRead])
def list_roles(db: Session = Depends(get_db),
               _=Depends(require_permission("admin.roles", "admin.users"))):
    roles = db.query(Role).order_by(Role.is_system.desc(), Role.name.asc()).all()
    return [_to_read(r) for r in roles]


@router.post("/roles", response_model=RoleRead)
def create_role(payload: RoleCreate, db: Session = Depends(get_db),
                _=Depends(require_permission("admin.roles"))):
    key = payload.key.strip().lower()
    if not _SLUG_RE.match(key):
        raise HTTPException(status_code=422,
                            detail="key must be 2–64 chars of a–z, 0–9, _ or -")
    if db.query(Role).filter(Role.key == key).first():
        raise HTTPException(status_code=409, detail=f"A role with key '{key}' already exists")

    role = Role(
        key=key,
        name=payload.name.strip(),
        description=(payload.description or "").strip(),
        is_system=False,
        is_admin=bool(payload.is_admin),
    )
    db.add(role)
    db.flush()
    _sync_permissions(db, role, payload.permissions or [])
    db.commit()
    db.refresh(role)
    return _to_read(role)


@router.patch("/roles/{role_id}", response_model=RoleRead)
def update_role(role_id: int, payload: RoleUpdate, db: Session = Depends(get_db),
                _=Depends(require_permission("admin.roles"))):
    role = db.get(Role, role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    if payload.name is not None:
        role.name = payload.name.strip()
    if payload.description is not None:
        role.description = payload.description.strip()

    if payload.is_admin is not None:
        # Safety: don't let the last admin role lose its is_admin flag.
        if role.is_admin and not payload.is_admin:
            other_admins = (
                db.query(Role)
                .filter(Role.is_admin == True, Role.id != role.id)  # noqa: E712
                .count()
            )
            if other_admins == 0:
                raise HTTPException(
                    status_code=400,
                    detail="Cannot remove admin flag from the last admin role",
                )
        role.is_admin = bool(payload.is_admin)

    if payload.permissions is not None:
        _sync_permissions(db, role, payload.permissions)

    db.commit()
    db.refresh(role)
    return _to_read(role)


@router.delete("/roles/{role_id}")
def delete_role(role_id: int, db: Session = Depends(get_db),
                _=Depends(require_permission("admin.roles"))):
    role = db.get(Role, role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    if role.is_system:
        raise HTTPException(status_code=400,
                            detail="System roles cannot be deleted (you can rename or edit their permissions)")
    if role.users:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete role '{role.name}' — still assigned to {len(role.users)} user(s). Re-assign first.",
        )
    db.delete(role)
    db.commit()
    return {"ok": True}
