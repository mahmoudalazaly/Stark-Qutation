"""Default admin-editable settings seeded on first run.

Terms choices mirror the options in the Quotation Offer Template so Sales
picks from a fixed list at submission time.

v1.4:
  - Bank Details now carry the real Stark Technology CIB account values
    (EGP + USD accounts, with the new USD IBAN EG240010022600000100063969618).
  - Company Signature is hardcoded to match the signature block at the end
    of the official quotation template, including the full social-link URLs.
    The email signature mirrors this exactly so the message body matches the
    attached .docx.
  - Admin can still override any field from Admin → Settings if something
    changes; the values below are simply the seed / fall-back values.
"""

DEFAULT_TERMS_CHOICES = {
    "payment_terms": [
        "100% advance payment",
        "50% advance, 50% upon delivery",
        "30% advance, 70% upon delivery",
        "Net 30 days after delivery",
        "Net 60 days after delivery",
    ],
    "currency_pricing": [
        "Prices quoted in EGP. Stark Technology reserves the right to revise pricing in the event of significant currency fluctuation.",
        "Prices quoted in USD, billed in EGP at CBE rate on date of payment receipt.",
        "Prices quoted in EUR, billed in EGP at CBE rate on date of payment receipt.",
        "Prices fixed in EGP for the validity period.",
    ],
    "vat": [
        "VAT 14% exclusive (added to invoice)",
        "VAT 14% inclusive (already included in prices)",
        "VAT exempt",
    ],
    "delivery_timeline": [
        "2–4 weeks after receipt of advance payment",
        "4–6 weeks after receipt of advance payment",
        "6–8 weeks after receipt of advance payment",
        "Ex-stock, immediate delivery",
        "As per project plan agreed at kickoff",
    ],
    "validity": [
        "15",
        "30",
        "45",
        "60",
        "90",
    ],
    "warranty_support": [
        "Standard manufacturer warranty applies. Extended support available upon request.",
        "1-year Stark Technology support + manufacturer warranty",
        "2-year Stark Technology support + manufacturer warranty",
        "3-year on-site support included",
        "No warranty (spare parts / consumables)",
    ],
}


DEFAULT_BOM_COLUMNS = [
    {"key": "item",        "label": "ITEM",                   "type": "text",   "required": True,  "width": 160},
    {"key": "part_number", "label": "Part Number",            "type": "text",   "required": False, "width": 140},
    {"key": "description", "label": "Description",            "type": "text",   "required": True,  "width": 320},
    {"key": "qty",         "label": "QTY",                    "type": "number", "required": True,  "width": 70},
    {"key": "unit_cost",   "label": "Unit Price (Our Cost)",  "type": "money",  "required": True,  "width": 150},
    {"key": "unit_price",  "label": "Unit Price (End User)",  "type": "money",  "required": True,  "width": 160},
    {"key": "vat_status",  "label": "VAT Status",             "type": "vat",    "required": True,  "width": 130,
     "options": ["exclusive", "inclusive"]},
    {"key": "supplier",    "label": "Supplier Name",          "type": "text",   "required": True,  "width": 180},
    {"key": "notes",       "label": "Notes",                  "type": "text",   "required": False, "width": 180},
]


# NOTE: signature_html is kept for v1.3.x backwards-compat but is now ignored
# in favour of the auto-built signature from `company_signature` + `bank_details`.
DEFAULT_EMAIL_TEMPLATE = {
    "default_subject": "Stark Technology — Quotation Offer {reference}",
    "default_body_html": """
<p>Dear {attn_name},</p>
<p>Please find attached our quotation offer <strong>{reference}</strong> for <em>{subject}</em>.</p>
<p>Kindly review and let us know if you have any questions or require any adjustments.</p>
<p>We look forward to hearing from you.</p>
""".strip(),
    "signature_html": "",
}


DEFAULT_GENERAL = {
    "vat_rate": 0.14,
    "quotation_prefix": "ST-QO",
}


# ─── Bank details (rendered at the end of each quotation .docx) ──────────────
# Stark Technology — CIB (Commercial International Bank) accounts.
# The EGP and USD lines are rendered on a single line separated by " | " so
# the output exactly matches the Bank Details block in the master template.
#
# If the bank ever changes, edit this file OR override via Admin → Settings.
DEFAULT_BANK_DETAILS = {
    "bank_name":      "CIB – Commercial International Bank",
    "account_name":   "STARK TECHNOLOGY",
    # Dual-currency account fields — generator renders them as
    # "EGP: <egp_value>   |   USD: <usd_value>"
    "account_number_egp": "100034241397",
    "account_number_usd": "100063969618",
    "iban_egp":           "EG110010004200000100034241397",
    "iban_usd":           "EG240010022600000100063969618",
    "swift":              "CIBEEGCX",
    "branch":             "",
    # Back-compat single fields (kept populated for any code still reading them)
    "account_number": "EGP: 100034241397   |   USD: 100063969618",
    "iban":           "EGP: EG110010004200000100034241397   |   USD: EG240010022600000100063969618",
}


# ─── Company signature — mirrors the offer template's signature block ────────
# This is the signature that appears at the end of every generated .docx AND
# gets auto-appended to every outgoing email, so what Sales types in the email
# body is always followed by the same official Stark Technology footer.
#
# Values extracted from "Office Network Offer - ST-QO-1002V2-2026.docx".
DEFAULT_COMPANY_SIGNATURE = {
    "contact_name":   "Sales Department",
    "contact_title":  "Stark Technology",
    "phone":          "+20 2 35375791",
    "email":          "sales@starktechnology.net",
    "website":        "starktechnology.net",
    "address":        "Smart Village, B115, Kerdasa, Giza 12577 – Egypt",
    "tax_id":         "535-720-270",
    "commercial_no":  "9116",
    "tagline":        "Your IT Partner",
    "socials": [
        {"platform": "website",   "url": "https://starktechnology.net/"},
        {"platform": "linkedin",  "url": "https://www.linkedin.com/company/stark-technology/"},
        {"platform": "facebook",  "url": "https://www.facebook.com/starktechnology.net"},
        {"platform": "x",         "url": "https://x.com/StarkTechEG"},
        {"platform": "instagram", "url": "https://www.instagram.com/starktechnologyit/"},
    ],
}
