"""Quotation generation + download + send-email.

Only Sales (and Admin) can create quotations.
"""
import os
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import settings
from app.models import Order, Quotation, QuotationCounter, AppSetting, User
from app.schemas import (
    QuotationCreate, QuotationRead, QuotationSendIn, TermsChoicesOut,
)
from app.api.deps import require_permission
from app.services.quotation_generator import generate_quotation_docx, safe_filename
from app.services.email_service import send_quotation_email
from app.services.signature_builder import build_email_signature_html, get_logo_attachment

router = APIRouter(prefix="/quotations", tags=["quotations"])


def _get_setting(db: Session, key: str, default=None):
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    return row.value if row else default


def _allocate_number(db: Session) -> int:
    counter = db.get(QuotationCounter, 1)
    if not counter:
        counter = QuotationCounter(id=1, next_number=1001)
        db.add(counter)
        db.flush()
    num = counter.next_number
    counter.next_number = num + 1
    return num


@router.get("/email-signature-preview")
def email_signature_preview(
    db: Session = Depends(get_db),
    _=Depends(require_permission("quotation.send", "quotation.generate")),
    include_bank_details: bool = False,
):
    """Return the current auto-built email signature HTML (v1.4).

    The frontend Send dialog calls this to show Sales exactly what will be
    appended to their message.
    """
    company_signature = _get_setting(db, "company_signature", {}) or {}
    bank_details      = _get_setting(db, "bank_details", {}) or {}
    html = build_email_signature_html(
        company_signature=company_signature,
        bank_details=bank_details,
        include_logo=True,
        include_bank_details=include_bank_details,
    )
    return {"signature_html": html}


@router.get("/terms-choices", response_model=TermsChoicesOut)
def get_terms_choices(db: Session = Depends(get_db)):
    choices = _get_setting(db, "terms_choices", {}) or {}
    return TermsChoicesOut(
        payment_terms      = choices.get("payment_terms", []),
        currency_pricing   = choices.get("currency_pricing", []),
        vat                = choices.get("vat", []),
        delivery_timeline  = choices.get("delivery_timeline", []),
        validity           = choices.get("validity", []),
        warranty_support   = choices.get("warranty_support", []),
    )


@router.post("/orders/{order_id}", response_model=QuotationRead)
def create_quotation_for_order(
    order_id: int,
    payload: QuotationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("quotation.generate")),
):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if not order.bom_items:
        raise HTTPException(status_code=400, detail="Order has no BOM items — cannot generate quotation")

    # Allocate a quotation number (atomic within this transaction)
    year = datetime.now().year
    number = _allocate_number(db)
    prefix = _get_setting(db, "quotation_prefix", "ST-QO") or "ST-QO"
    reference = f"{prefix}-{number}-{year}"
    subject = order.name

    # Build BOM payload for the generator. We pass End User unit_price + the
    # per-item vat_status; the generator handles net/VAT/gross math itself.
    bom_payload = [
        {
            "item":        b.item,
            "description": b.description,
            "qty":         b.qty,
            "unit_price":  b.unit_price,     # End User price (what appears in the quote)
            "vat_status":  b.vat_status,     # "inclusive" | "exclusive"
        }
        for b in order.bom_items
    ]

    vat_rate = float(_get_setting(db, "vat_rate", 0.14) or 0.14)
    bank_details      = _get_setting(db, "bank_details", {}) or {}
    company_signature = _get_setting(db, "company_signature", {}) or {}

    docx_bytes, totals = generate_quotation_docx(
        bom_items=bom_payload,
        client_name=order.client_name,
        attn=order.client_attention_name,
        attn_email=order.client_attention_email,
        address=order.client_address,
        city=order.client_city,
        reference=reference,
        subject=subject,
        prepared_by=user.full_name or user.email,
        payment_terms=payload.payment_terms,
        currency_pricing=payload.currency_pricing,
        vat=payload.vat,
        delivery_timeline=payload.delivery_timeline,
        validity=payload.validity,
        warranty_support=payload.warranty_support,
        currency=order.currency,
        vat_rate=vat_rate,
        bank_details=bank_details,
        company_signature=company_signature,
    )

    # Filename: QO-XXXX-YYYY-Subject.docx
    filename = safe_filename([f"QO-{number}-{year}", subject])
    storage_dir = Path(settings.STORAGE_DIR) / str(year)
    storage_dir.mkdir(parents=True, exist_ok=True)
    file_path = storage_dir / filename
    file_path.write_bytes(docx_bytes)

    q = Quotation(
        order_id=order.id,
        number=number, year=year, reference=reference,
        subject=subject,
        payment_terms=payload.payment_terms,
        currency_pricing=payload.currency_pricing,
        vat=payload.vat,
        delivery_timeline=payload.delivery_timeline,
        validity=payload.validity,
        warranty_support=payload.warranty_support,
        subtotal=totals["subtotal"],
        vat_amount=totals["vat_amount"],
        grand_total=totals["grand_total"],
        filename=filename,
        file_path=str(file_path),
        email_log=[],
        created_by_id=user.id,
    )
    db.add(q)
    db.commit()
    db.refresh(q)
    return q


@router.get("/{quotation_id}", response_model=QuotationRead)
def get_quotation(quotation_id: int, db: Session = Depends(get_db),
                  _=Depends(require_permission("quotation.download", "quotation.generate"))):
    q = db.get(Quotation, quotation_id)
    if not q:
        raise HTTPException(status_code=404, detail="Quotation not found")
    return q


@router.get("/{quotation_id}/download")
def download_quotation(quotation_id: int, db: Session = Depends(get_db),
                       _=Depends(require_permission("quotation.download"))):
    q = db.get(Quotation, quotation_id)
    if not q:
        raise HTTPException(status_code=404, detail="Quotation not found")
    if not os.path.exists(q.file_path):
        raise HTTPException(status_code=410, detail="Quotation file no longer exists on disk")
    return FileResponse(
        path=q.file_path,
        filename=q.filename,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@router.post("/{quotation_id}/regenerate", response_model=QuotationRead)
def regenerate_quotation(quotation_id: int, db: Session = Depends(get_db),
                         user: User = Depends(require_permission("quotation.regenerate"))):
    q = db.get(Quotation, quotation_id)
    if not q:
        raise HTTPException(status_code=404, detail="Quotation not found")
    order = q.order
    if not order.bom_items:
        raise HTTPException(status_code=400, detail="Order has no BOM items")

    vat_rate = float(_get_setting(db, "vat_rate", 0.14) or 0.14)
    bank_details      = _get_setting(db, "bank_details", {}) or {}
    company_signature = _get_setting(db, "company_signature", {}) or {}

    docx_bytes, totals = generate_quotation_docx(
        bom_items=[
            {"item": b.item, "description": b.description, "qty": b.qty,
             "unit_price": b.unit_price, "vat_status": b.vat_status}
            for b in order.bom_items
        ],
        client_name=order.client_name,
        attn=order.client_attention_name,
        attn_email=order.client_attention_email,
        address=order.client_address,
        city=order.client_city,
        reference=q.reference,
        subject=q.subject,
        prepared_by=user.full_name or user.email,
        payment_terms=q.payment_terms,
        currency_pricing=q.currency_pricing,
        vat=q.vat,
        delivery_timeline=q.delivery_timeline,
        validity=q.validity,
        warranty_support=q.warranty_support,
        currency=order.currency,
        vat_rate=vat_rate,
        bank_details=bank_details,
        company_signature=company_signature,
    )

    Path(q.file_path).write_bytes(docx_bytes)
    q.subtotal    = totals["subtotal"]
    q.vat_amount  = totals["vat_amount"]
    q.grand_total = totals["grand_total"]
    db.commit()
    db.refresh(q)
    return q


@router.post("/{quotation_id}/send")
def send_quotation(
    quotation_id: int,
    payload: QuotationSendIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("quotation.send")),
):
    q = db.get(Quotation, quotation_id)
    if not q:
        raise HTTPException(status_code=404, detail="Quotation not found")
    if not settings.graph_mail_enabled:
        raise HTTPException(
            status_code=503,
            detail="Email sending is not configured. Set M365 + GRAPH_SENDER_UPN env variables, or download the file and send manually.",
        )
    if not payload.to:
        raise HTTPException(status_code=422, detail="At least one recipient is required")

    subject = payload.subject or q.subject

    # Auto-append the company signature (with inline Stark logo + social
    # links) so it always matches what's printed in the quotation .docx.
    company_signature = _get_setting(db, "company_signature", {}) or {}
    bank_details      = _get_setting(db, "bank_details", {}) or {}
    signature_html = build_email_signature_html(
        company_signature=company_signature,
        bank_details=bank_details,
        include_logo=True,
        include_bank_details=payload.include_bank_details,
    )
    full_body = (payload.body_html or "") + "\n" + signature_html

    logo_attachment = get_logo_attachment()
    inline_attachments = [logo_attachment] if logo_attachment else None

    result = send_quotation_email(
        to_recipients=payload.to,
        cc_recipients=payload.cc,
        subject=subject,
        body_html=full_body,
        attachment_path=q.file_path,
        attachment_name=q.filename,
        inline_attachments=inline_attachments,
    )

    entry = {
        "sent_at":  datetime.utcnow().isoformat() + "Z",
        "sent_by":  user.email,
        "to":       list(payload.to),
        "cc":       list(payload.cc),
        "subject":  subject,
        "result":   result,
    }
    q.email_log = (q.email_log or []) + [entry]
    db.commit()
    return {"ok": True, "log_entry": entry}
