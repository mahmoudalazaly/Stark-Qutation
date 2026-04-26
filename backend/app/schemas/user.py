from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, computed_field, model_validator


class RoleSummary(BaseModel):
    """Embedded role summary on user responses."""
    id: int
    key: str
    name: str
    is_admin: bool
    permissions: list[str] = []

    class Config:
        from_attributes = True


class UserRead(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role_id: int
    role: RoleSummary
    is_active: bool
    is_m365: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None

    class Config:
        from_attributes = True

    @model_validator(mode="before")
    @classmethod
    def _attach_role_summary(cls, obj):
        # When given a SQLAlchemy User, project the role_rel into `role`
        # and flatten permissions for easy frontend consumption.
        if hasattr(obj, "role_rel") and obj.role_rel is not None:
            r = obj.role_rel
            role = {
                "id": r.id,
                "key": r.key,
                "name": r.name,
                "is_admin": r.is_admin,
                "permissions": sorted(r.permission_keys),
            }
            # Pydantic v2 will look this up; we set it on a dict-ish view
            # by returning a dict composed from the ORM object.
            return {
                "id": obj.id,
                "email": obj.email,
                "full_name": obj.full_name,
                "role_id": obj.role_id,
                "role": role,
                "is_active": obj.is_active,
                "is_m365": obj.is_m365,
                "created_at": obj.created_at,
                "last_login_at": obj.last_login_at,
            }
        return obj


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = ""
    role_id: int
    password: Optional[str] = Field(default=None, min_length=8, description="Required for local users")
    is_m365: bool = False


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role_id: Optional[int] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead
