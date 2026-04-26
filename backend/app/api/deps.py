"""Shared FastAPI dependencies: DB session, current user, role/permission gates.

As of v1.4, role-based gates are thin wrappers around permission checks. Old
`require_admin` / `require_sales` / `require_procurement` helpers remain for
backwards compatibility with code paths that haven't been ported yet, but new
endpoints should prefer `require_permission("…")` so custom roles Just Work.
"""
from typing import Callable, Iterable
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import JWTError

from app.database import get_db
from app.models import User, UserRole
from app.services.auth_service import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = decode_token(token)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    email = payload.get("sub")
    if not email:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    user = db.query(User).filter(User.email == email, User.is_active == True).first()  # noqa
    if not user:
        raise HTTPException(status_code=401, detail="User not found or disabled")
    return user


# ─── Permission-based gates (preferred) ──────────────────────────────────────
def require_permission(*permission_keys: str) -> Callable:
    """Any-of: user passes if they hold any one of the listed permissions.

    Admins (role.is_admin=True) always pass regardless of the matrix.
    """
    if not permission_keys:
        raise ValueError("require_permission called with no permission keys")

    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.is_admin:
            return user
        granted = user.role_rel.permission_keys if user.role_rel else set()
        if not any(p in granted for p in permission_keys):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires permission: {list(permission_keys)}",
            )
        return user
    return _dep


# ─── Legacy role-based gates (kept for existing callers) ─────────────────────
def require_roles(*allowed: UserRole) -> Callable:
    allowed_keys = {r.value for r in allowed}

    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.is_admin:
            return user
        role_key = user.role_rel.key if user.role_rel else None
        if role_key not in allowed_keys:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {sorted(allowed_keys)}",
            )
        return user
    return _dep


require_admin       = require_permission("admin.users", "admin.roles", "admin.settings")
require_sales       = require_permission("quotation.generate")
require_procurement = require_permission("orders.edit", "orders.create")
