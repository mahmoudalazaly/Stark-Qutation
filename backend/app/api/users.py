"""User management — requires `admin.users` permission (v1.4).

Roles are now referenced by `role_id`. The frontend should load roles from
`GET /admin/roles` and present them as a dropdown when creating/editing users.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Role
from app.schemas import UserRead, UserCreate, UserUpdate
from app.services.auth_service import hash_password
from app.api.deps import require_permission

router = APIRouter(prefix="/users", tags=["users"])


def _get_role_or_404(db: Session, role_id: int) -> Role:
    r = db.get(Role, role_id)
    if not r:
        raise HTTPException(status_code=404, detail=f"Role id={role_id} not found")
    return r


@router.get("", response_model=list[UserRead])
def list_users(db: Session = Depends(get_db),
               _=Depends(require_permission("admin.users"))):
    return db.query(User).order_by(User.created_at.desc()).all()


@router.post("", response_model=UserRead)
def create_user(payload: UserCreate, db: Session = Depends(get_db),
                _=Depends(require_permission("admin.users"))):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email already exists")
    if not payload.is_m365 and not payload.password:
        raise HTTPException(status_code=422, detail="Local users require a password")
    _get_role_or_404(db, payload.role_id)

    u = User(
        email=payload.email,
        full_name=payload.full_name,
        role_id=payload.role_id,
        is_m365=payload.is_m365,
        hashed_password=hash_password(payload.password) if payload.password else None,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@router.patch("/{user_id}", response_model=UserRead)
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db),
                _=Depends(require_permission("admin.users"))):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    if payload.full_name is not None:  u.full_name = payload.full_name
    if payload.role_id is not None:
        _get_role_or_404(db, payload.role_id)
        u.role_id = payload.role_id
    if payload.is_active is not None:  u.is_active = payload.is_active
    if payload.password:               u.hashed_password = hash_password(payload.password)
    db.commit()
    db.refresh(u)
    return u


@router.delete("/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db),
                admin: User = Depends(require_permission("admin.users"))):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    if u.id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account")
    db.delete(u)
    db.commit()
    return {"ok": True}
