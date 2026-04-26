from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class RoleRead(BaseModel):
    id: int
    key: str
    name: str
    description: str = ""
    is_system: bool = False
    is_admin: bool = False
    permissions: list[str] = []
    created_at: datetime

    class Config:
        from_attributes = True


class RoleCreate(BaseModel):
    key: str = Field(..., min_length=2, max_length=64,
                     description="Stable slug (lowercase, a–z, 0–9, _, -)")
    name: str = Field(..., min_length=1, max_length=128)
    description: str = ""
    is_admin: bool = False
    permissions: list[str] = []


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    description: Optional[str] = None
    is_admin: Optional[bool] = None
    permissions: Optional[list[str]] = None


class PermissionItem(BaseModel):
    key: str
    label: str
    group: str


class PermissionCatalogueOut(BaseModel):
    permissions: list[PermissionItem]
