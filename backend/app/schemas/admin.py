from typing import Any, Optional
from pydantic import BaseModel, Field


class TermsChoicesUpdate(BaseModel):
    payment_terms: list[str]
    currency_pricing: list[str]
    vat: list[str]
    delivery_timeline: list[str]
    validity: list[str]
    warranty_support: list[str]


class BOMColumn(BaseModel):
    key: str
    label: str
    type: str = "text"    # text | number | money
    required: bool = False
    width: int = 150


class BOMColumnsUpdate(BaseModel):
    columns: list[BOMColumn]


class EmailTemplateUpdate(BaseModel):
    default_subject: str
    default_body_html: str
    signature_html: str = Field(
        default="",
        description="Deprecated in v1.4: signature is now auto-built from company_signature + bank_details. Kept for backwards-compat.",
    )


# ─── Bank details (shown in quotation + email signature) ─────────────────────
# v1.4 extended with dual-currency EGP/USD fields to match the authoritative
# Office Network Offer template. Legacy single-line `account_number` / `iban`
# are kept populated for backwards-compat but the generator prefers the
# dual-currency fields when available.
class BankDetailsUpdate(BaseModel):
    bank_name: str = ""
    account_name: str = ""
    # Dual-currency values — preferred
    account_number_egp: str = ""
    account_number_usd: str = ""
    iban_egp: str = ""
    iban_usd: str = ""
    swift: str = ""
    branch: str = ""
    # Legacy single-line values (derived from the above when both are given)
    account_number: str = ""
    iban: str = ""


# ─── Company signature + contact + social links ──────────────────────────────
class SocialLink(BaseModel):
    platform: str   # "linkedin" | "facebook" | "x" | "instagram" | "website"
    url: str = ""


class CompanySignatureUpdate(BaseModel):
    # Primary contact line
    contact_name: str = ""
    contact_title: str = ""
    # Contact details (may mirror footer)
    phone: str = ""
    email: str = ""
    website: str = ""
    address: str = ""
    # Legal / regulatory identifiers (shown in footer, optional)
    tax_id: str = ""
    commercial_no: str = ""
    # Social + website links, ordered as admin wants them to appear
    socials: list[SocialLink] = []
    # Optional tagline or closing line
    tagline: str = ""


class SettingIn(BaseModel):
    key: str
    value: Any
