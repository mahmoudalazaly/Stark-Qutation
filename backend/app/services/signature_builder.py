"""Build the HTML signature block appended to every outgoing email.

The signature **mirrors the signature block at the end of every generated
quotation .docx** — same contact details, same social links, same layout —
so the body of the email always matches the attached offer.

Design notes:
  - The Stark Technology logo is embedded inline via Microsoft Graph's
    `contentId` / `isInline` file-attachment pattern. HTML references it
    as `cid:stark-logo`.
  - Social icons render as small rounded blue boxes with a white letter
    (LinkedIn "in", Facebook "f", X "𝕏", Instagram "◼", Website "🌐"). We
    chose glyph boxes rather than six more inline attachments because most
    corporate mail clients (Outlook, Gmail, iOS Mail) render them identically
    and the message stays small.
  - The signature is driven by `app/defaults.py → DEFAULT_COMPANY_SIGNATURE`
    with optional overrides from `app_settings.company_signature`. If an
    override field is blank the default is used — so forgetting to set
    something in Admin never breaks the email.
"""
from __future__ import annotations

import base64
import html
from pathlib import Path
from functools import lru_cache

from app.defaults import DEFAULT_COMPANY_SIGNATURE, DEFAULT_BANK_DETAILS


LOGO_CID = "stark-logo"

# Preferred logo: bundled PNG in the templates dir (reasonably sized,
# email-client-friendly). Falls back to the full-resolution JPEG if PNG
# is missing, and finally to None if neither is present.
_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
LOGO_PNG = _TEMPLATES_DIR / "stark-logo.png"
LOGO_JPG = _TEMPLATES_DIR / "stark-logo.jpeg"


@lru_cache(maxsize=1)
def _logo_bytes_and_type() -> tuple[bytes, str, str] | None:
    """Return (raw_bytes, content_type, filename) for the inline logo, or None."""
    if LOGO_PNG.exists():
        return LOGO_PNG.read_bytes(), "image/png", "stark-logo.png"
    if LOGO_JPG.exists():
        return LOGO_JPG.read_bytes(), "image/jpeg", "stark-logo.jpg"
    return None


def get_logo_attachment() -> dict | None:
    """Return a Microsoft Graph inline fileAttachment for the Stark logo, or
    None if no logo file is available. Append this to `message.attachments`
    on every sendMail call so `<img src="cid:stark-logo">` resolves.
    """
    result = _logo_bytes_and_type()
    if not result:
        return None
    data, content_type, name = result
    return {
        "@odata.type":  "#microsoft.graph.fileAttachment",
        "name":         name,
        "contentType":  content_type,
        "contentBytes": base64.b64encode(data).decode("ascii"),
        "contentId":    LOGO_CID,
        "isInline":     True,
    }


# ─── Inline social icons (SVG data-URIs) ─────────────────────────────────────
# Using data-URI SVGs keeps the email self-contained (no extra attachments
# per icon) and renders crisply in Outlook, Gmail, and iOS Mail.
# Each icon is a 24×24 filled square in Stark blue (#1F4E79) with the
# platform glyph in white.
_STARK_BLUE = "1F4E79"

def _svg_icon(glyph_svg_inner: str, bg: str = _STARK_BLUE) -> str:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
        f'<rect width="24" height="24" rx="3" fill="#{bg}"/>'
        f'{glyph_svg_inner}'
        f'</svg>'
    )
    return "data:image/svg+xml;utf8," + svg.replace("#", "%23").replace('"', "'").replace(" ", "%20")


# Glyph SVG paths (in a 24×24 box, painted white)
_GLYPHS = {
    "website":   '<path fill="white" d="M12 4a8 8 0 100 16 8 8 0 000-16zm6 8a6 6 0 01-.5 2.4h-3c.1-.8.2-1.6.2-2.4s-.1-1.6-.2-2.4h3c.3.8.5 1.6.5 2.4zM12 6c.9 0 1.9 1.2 2.4 3h-4.8c.5-1.8 1.5-3 2.4-3zm-3.7 2H6.4A6 6 0 0112 6.3 5 5 0 008.3 8zm-.2 2H8c-.1.8-.2 1.6-.2 2.4 0 .8.1 1.6.2 2.4h.1l-.1.2c-.1.7-.2 1.4-.3 2H6.4A6 6 0 016 12c0-.8.2-1.6.4-2.4zm.7 4.4c-.1-.8-.2-1.6-.2-2.4 0-.8.1-1.6.2-2.4h5.4c.1.8.2 1.6.2 2.4 0 .8-.1 1.6-.2 2.4H8.8zM12 18c-.9 0-1.9-1.2-2.4-3h4.8c-.5 1.8-1.5 3-2.4 3zm3.5-3.6l-.2 1c-.1.6-.3 1.1-.5 1.6A5.9 5.9 0 0017.6 15h-2.1z"/>',
    "linkedin":  '<path fill="white" d="M6.5 9h2.8v9H6.5V9zm1.4-4a1.6 1.6 0 110 3.2 1.6 1.6 0 010-3.2zM11 9h2.7v1.3c.4-.7 1.3-1.5 2.7-1.5 2.9 0 3.4 1.9 3.4 4.4V18h-2.8v-4c0-1 0-2.3-1.4-2.3s-1.6 1.1-1.6 2.2V18H11V9z"/>',
    "facebook":  '<path fill="white" d="M14 7h2V4h-2.5C12 4 11 5.2 11 6.6V9H9v3h2v7h3v-7h2.2l.5-3H14V7.2c0-.1 0-.2.1-.2z"/>',
    "x":         '<path fill="white" d="M17.4 5h2.3l-5 5.7 5.9 8.3h-4.6l-3.6-5-4.1 5H5.9l5.3-6.1L5.5 5h4.7l3.3 4.6L17.4 5zm-.8 12.5h1.3L8.4 6.4H7l9.6 11.1z"/>',
    "instagram": '<path fill="white" d="M12 5.6c2.1 0 2.3 0 3.1.1.9 0 1.6.3 2 .9.6.6.8 1 .9 2 0 .8.1 1 .1 3.1s0 2.3-.1 3.1c0 1-.3 1.4-.9 2s-1.1.9-2 .9c-.8 0-1 .1-3.1.1s-2.3 0-3.1-.1c-.9 0-1.6-.3-2-.9-.6-.6-.8-1-.9-2 0-.8-.1-1-.1-3.1s0-2.3.1-3.1c.1-1 .3-1.4.9-2s1.1-.9 2-.9c.8-.1 1-.1 3.1-.1zM12 4c-2.1 0-2.4 0-3.2.1-1.3 0-2.3.4-3 1.1-.7.7-1.1 1.7-1.1 3S4.6 9.7 4.6 12s0 2.4.1 3.2c0 1.3.4 2.3 1.1 3 .7.7 1.7 1.1 3 1.1s1.1.1 3.2.1 2.4 0 3.2-.1c1.3 0 2.3-.4 3-1.1.7-.7 1.1-1.7 1.1-3s.1-1.1.1-3.2 0-2.4-.1-3.2c0-1.3-.4-2.3-1.1-3-.7-.7-1.7-1.1-3-1.1S14.1 4 12 4zm0 3.9a4.1 4.1 0 100 8.2 4.1 4.1 0 000-8.2zm0 6.8A2.7 2.7 0 1112 9a2.7 2.7 0 010 5.7zM16.4 6.7a1 1 0 100 2 1 1 0 000-2z"/>',
}


def _icon_url(platform: str) -> str:
    glyph = _GLYPHS.get((platform or "").lower())
    if not glyph:
        return ""
    return _svg_icon(glyph)


def _social_label(platform: str) -> str:
    return {
        "linkedin":  "LinkedIn",
        "facebook":  "Facebook",
        "x":         "X (Twitter)",
        "twitter":   "X (Twitter)",
        "instagram": "Instagram",
        "website":   "Website",
    }.get((platform or "").lower(), (platform or "Link").title())


def _merge_sig(override: dict | None) -> dict:
    """Return the effective company signature: defaults overlaid with admin edits."""
    merged = dict(DEFAULT_COMPANY_SIGNATURE)
    if override:
        for k, v in (override or {}).items():
            if v in (None, ""):
                continue
            if k == "socials":
                if isinstance(v, list) and v:
                    merged["socials"] = v
            else:
                merged[k] = v
    return merged


def _merge_bank(override: dict | None) -> dict:
    merged = dict(DEFAULT_BANK_DETAILS)
    if override:
        for k, v in (override or {}).items():
            if v not in (None, ""):
                merged[k] = v
    return merged


def build_email_signature_html(
    company_signature: dict | None = None,
    bank_details: dict | None = None,
    *,
    include_logo: bool = True,
    include_bank_details: bool = False,
) -> str:
    """Produce the HTML signature block (Stark logo + contact + socials + optional bank info).

    `include_logo` injects an `<img src="cid:stark-logo">`. The caller must
    attach `get_logo_attachment()` to the outgoing Graph message so the image
    actually resolves at the client.

    `include_bank_details` is off by default. Sales can toggle it on per-send
    from the Send dialog (useful for invoices or payment-reminder emails).
    """
    sig  = _merge_sig(company_signature)
    bank = _merge_bank(bank_details)

    contact_name  = sig.get("contact_name")  or "Sales Department"
    contact_title = sig.get("contact_title") or "Stark Technology"
    tagline       = sig.get("tagline")       or ""
    phone   = sig.get("phone")   or ""
    email   = sig.get("email")   or ""
    website = sig.get("website") or ""
    address = sig.get("address") or ""

    # ── Logo column ────────────────────────────────────────────────────────
    logo_html = ""
    if include_logo and _logo_bytes_and_type():
        logo_html = (
            f'<td style="vertical-align:top; padding-right:18px; width:160px;">'
            f'<img src="cid:{LOGO_CID}" alt="Stark Technology" '
            f'style="width:150px; height:auto; display:block; border:0;"/>'
            f'</td>'
        )

    # ── Name / title / tagline block ───────────────────────────────────────
    name_block = (
        f'<div style="font-family:\'Segoe UI\',Arial,sans-serif;">'
        f'  <div style="font-size:11px; color:#595959;">Best regards,</div>'
        f'  <div style="font-size:15px; font-weight:700; color:#1F4E79; margin-top:2px;">{html.escape(contact_name)}</div>'
        f'  <div style="font-size:12px; color:#595959;">{html.escape(contact_title)}'
        + (f' &nbsp;·&nbsp; <em>{html.escape(tagline)}</em>' if tagline else "")
        + '</div>'
        f'</div>'
    )

    # ── Contact line (phone · email · website) ─────────────────────────────
    items: list[str] = []
    if phone:
        items.append(
            f'<span style="color:#1F4E79;">📞</span>&nbsp;'
            f'<a href="tel:{html.escape(phone.replace(" ", ""))}" style="color:#1F4E79; text-decoration:none;">'
            f'{html.escape(phone)}</a>'
        )
    if email:
        items.append(
            f'<span style="color:#1F4E79;">✉</span>&nbsp;'
            f'<a href="mailto:{html.escape(email)}" style="color:#1F4E79; text-decoration:none;">'
            f'{html.escape(email)}</a>'
        )
    if website:
        href = website if website.startswith(("http://", "https://")) else f"https://{website}"
        items.append(
            f'<span style="color:#1F4E79;">🌐</span>&nbsp;'
            f'<a href="{html.escape(href)}" style="color:#1F4E79; text-decoration:none;">'
            f'{html.escape(website)}</a>'
        )
    contact_line = " &nbsp;·&nbsp; ".join(items)

    # ── Social-icon row (SVG data-URIs so the email carries no extra atts.) ──
    socials_html = ""
    social_links: list[str] = []
    for link in sig.get("socials") or []:
        url = (link.get("url") or "").strip()
        if not url:
            continue
        platform = (link.get("platform") or "").lower()
        url_icon = _icon_url(platform)
        if not url_icon:
            continue
        label = _social_label(platform)
        social_links.append(
            f'<a href="{html.escape(url)}" title="{html.escape(label)}" '
            f'style="display:inline-block; margin-right:6px; text-decoration:none;">'
            f'<img src="{url_icon}" alt="{html.escape(label)}" width="22" height="22" '
            f'style="display:inline-block; border:0; vertical-align:middle;"/>'
            f'</a>'
        )
    if social_links:
        socials_html = (
            '<div style="margin-top:8px;">'
            + "".join(social_links)
            + '</div>'
        )

    address_html = (
        f'<div style="font-size:11px; color:#7f7f7f; margin-top:6px;">'
        f'{html.escape(address)}</div>' if address else ""
    )

    # ── Optional bank-details block ────────────────────────────────────────
    bank_html = ""
    if include_bank_details and any(bank.values()):
        egp_acc = bank.get("account_number_egp") or ""
        usd_acc = bank.get("account_number_usd") or ""
        egp_iban = bank.get("iban_egp") or ""
        usd_iban = bank.get("iban_usd") or ""
        acc_line = (bank.get("account_number") or "").strip()
        iban_line = (bank.get("iban") or "").strip()
        # Prefer the structured EGP+USD values if present
        if egp_acc or usd_acc:
            parts = []
            if egp_acc: parts.append(f"EGP: {egp_acc}")
            if usd_acc: parts.append(f"USD: {usd_acc}")
            acc_line = "   |   ".join(parts)
        if egp_iban or usd_iban:
            parts = []
            if egp_iban: parts.append(f"EGP: {egp_iban}")
            if usd_iban: parts.append(f"USD: {usd_iban}")
            iban_line = "   |   ".join(parts)

        rows = []
        for label, val in [
            ("Bank Name",      bank.get("bank_name", "")),
            ("Account Name",   bank.get("account_name", "")),
            ("Account Number", acc_line),
            ("IBAN",           iban_line),
            ("SWIFT / BIC",    bank.get("swift", "")),
            ("Branch",         bank.get("branch", "")),
        ]:
            val = (val or "").strip()
            if not val:
                continue
            rows.append(
                f'<tr>'
                f'  <td style="padding:1px 10px 1px 0; color:#595959; font-weight:600; white-space:nowrap;">{html.escape(label)}:</td>'
                f'  <td style="padding:1px 0; color:#333;">{html.escape(val)}</td>'
                f'</tr>'
            )
        if rows:
            bank_html = (
                '<div style="margin-top:12px; padding:10px 12px; background:#F3F6FA; '
                'border-left:3px solid #1F4E79; font-family:\'Segoe UI\',Arial,sans-serif; '
                'font-size:11px;">'
                '<div style="font-weight:700; color:#1F4E79; margin-bottom:5px;">Bank Details</div>'
                '<table cellspacing="0" cellpadding="0" style="border-collapse:collapse;">'
                + "".join(rows) +
                '</table></div>'
            )

    return f"""
<hr style="border:none; border-top:1px solid #D9D9D9; margin:18px 0 12px 0;"/>
<table cellspacing="0" cellpadding="0" border="0"
       style="border-collapse:collapse; font-family:'Segoe UI',Arial,sans-serif;">
  <tr>
    {logo_html}
    <td style="vertical-align:top;">
      {name_block}
      <div style="margin-top:8px; font-size:12px;">{contact_line}</div>
      {socials_html}
      {address_html}
    </td>
  </tr>
</table>
{bank_html}
""".strip()
