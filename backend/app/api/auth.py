"""Authentication routes — local login + M365 SSO."""
import secrets
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Role
from app.schemas import LoginIn, TokenOut, UserRead
from app.services.auth_service import verify_password, create_access_token
from app.services import msal_auth
from app.config import settings
from app.api.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


def _default_sales_role_id(db: Session) -> int:
    """Resolve the id of the system 'sales' role — used when auto-provisioning
    M365 SSO users who haven't been granted a custom role yet.
    """
    r = db.query(Role).filter(Role.key == "sales").first()
    if not r:
        raise HTTPException(status_code=500,
                            detail="System role 'sales' not found — migration may be incomplete")
    return r.id


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not user.hashed_password or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")
    user.last_login_at = datetime.utcnow()
    db.commit()
    role_key = user.role_rel.key if user.role_rel else "sales"
    token = create_access_token(sub=user.email, role=role_key)
    return TokenOut(access_token=token, user=UserRead.model_validate(user))


@router.get("/me", response_model=UserRead)
def me(current: User = Depends(get_current_user)):
    return UserRead.model_validate(current)


@router.get("/m365/enabled")
def m365_enabled():
    return {"enabled": settings.m365_enabled}


@router.get("/m365/login")
def m365_login(request: Request):
    if not settings.m365_enabled:
        raise HTTPException(status_code=400, detail="M365 SSO not configured")
    state = secrets.token_urlsafe(32)
    url = msal_auth.get_auth_url(state=state)
    return {"auth_url": url, "state": state}


@router.get("/m365/callback")
def m365_callback(code: str, state: str, db: Session = Depends(get_db)):
    if not settings.m365_enabled:
        raise HTTPException(status_code=400, detail="M365 SSO not configured")
    result = msal_auth.acquire_token_by_code(code)
    if "access_token" not in result:
        raise HTTPException(status_code=400, detail=result.get("error_description", "M365 token exchange failed"))

    claims = result.get("id_token_claims", {})
    email = (claims.get("preferred_username") or claims.get("upn") or claims.get("email") or "").lower()
    name = claims.get("name") or email.split("@")[0]
    if not email:
        raise HTTPException(status_code=400, detail="M365 response did not include an email claim")

    user = db.query(User).filter(User.email == email).first()
    if not user:
        # Auto-provision with default Sales role; admin can change later
        user = User(
            email=email, full_name=name,
            role_id=_default_sales_role_id(db),
            is_active=True, is_m365=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        user.is_m365 = True
        if not user.full_name:
            user.full_name = name

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")

    user.last_login_at = datetime.utcnow()
    db.commit()
    role_key = user.role_rel.key if user.role_rel else "sales"
    token = create_access_token(sub=user.email, role=role_key)

    # Redirect back to frontend with token as URL fragment; frontend picks it up.
    frontend = settings.FRONTEND_ORIGIN.rstrip("/")
    return RedirectResponse(url=f"{frontend}/sso-landing#token={token}")
