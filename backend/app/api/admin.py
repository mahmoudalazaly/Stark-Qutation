"""Admin-only customization endpoints.

Gated by specific permissions so custom roles can be granted narrow slices
of admin access (e.g. a "Finance" role with only `admin.settings` to edit
bank details, without also being able to create users).

Admin can edit:
  - Terms & conditions choices (Sales pick from these)
  - BOM column definitions
  - Email template defaults (subject / body / signature)
  - Bank details (rendered in quotation + email signature)
  - Company signature block (contact info + social links)
  - Any other setting by key
  - Upload a new quotation Word template (replaces the active one)
"""
import shutil
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AppSetting
from app.schemas.admin import (
    TermsChoicesUpdate, BOMColumnsUpdate, EmailTemplateUpdate,
    BankDetailsUpdate, CompanySignatureUpdate, SettingIn,
)
from app.services.quotation_generator import DEFAULT_TEMPLATE_PATH
from app.api.deps import require_permission

router = APIRouter(prefix="/admin", tags=["admin"])


def _upsert_setting(db: Session, key: str, value):
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if row:
        row.value = value
    else:
        db.add(AppSetting(key=key, value=value))
    db.commit()


@router.get("/settings/{key}")
def get_setting(key: str, db: Session = Depends(get_db),
                _=Depends(require_permission("admin.settings"))):
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if not row:
        raise HTTPException(status_code=404, detail="Setting not found")
    return {"key": row.key, "value": row.value, "updated_at": row.updated_at}


@router.get("/settings")
def list_settings(db: Session = Depends(get_db),
                  _=Depends(require_permission("admin.settings"))):
    rows = db.query(AppSetting).all()
    return [{"key": r.key, "value": r.value, "updated_at": r.updated_at} for r in rows]


@router.put("/settings")
def upsert_setting(payload: SettingIn, db: Session = Depends(get_db),
                   _=Depends(require_permission("admin.settings"))):
    _upsert_setting(db, payload.key, payload.value)
    return {"ok": True}


@router.put("/terms-choices")
def update_terms_choices(payload: TermsChoicesUpdate, db: Session = Depends(get_db),
                         _=Depends(require_permission("admin.settings"))):
    _upsert_setting(db, "terms_choices", payload.model_dump())
    return {"ok": True}


@router.put("/bom-columns")
def update_bom_columns(payload: BOMColumnsUpdate, db: Session = Depends(get_db),
                       _=Depends(require_permission("admin.settings"))):
    _upsert_setting(db, "bom_columns", [c.model_dump() for c in payload.columns])
    return {"ok": True}


@router.put("/email-template")
def update_email_template(payload: EmailTemplateUpdate, db: Session = Depends(get_db),
                          _=Depends(require_permission("admin.settings"))):
    _upsert_setting(db, "email_template", payload.model_dump())
    return {"ok": True}


@router.put("/bank-details")
def update_bank_details(payload: BankDetailsUpdate, db: Session = Depends(get_db),
                        _=Depends(require_permission("admin.settings"))):
    _upsert_setting(db, "bank_details", payload.model_dump())
    return {"ok": True}


@router.put("/company-signature")
def update_company_signature(payload: CompanySignatureUpdate, db: Session = Depends(get_db),
                             _=Depends(require_permission("admin.settings"))):
    _upsert_setting(db, "company_signature", payload.model_dump())
    return {"ok": True}


@router.post("/upload-quotation-template")
async def upload_quotation_template(
    file: UploadFile = File(...),
    _=Depends(require_permission("admin.settings")),
):
    if not file.filename.lower().endswith(".docx"):
        raise HTTPException(status_code=422, detail="Must be a .docx file")

    target = Path(DEFAULT_TEMPLATE_PATH)
    backup = target.with_suffix(".bak.docx")
    if target.exists():
        shutil.copy2(target, backup)

    with target.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    return {"ok": True, "path": str(target), "backup": str(backup) if target.exists() else None}
