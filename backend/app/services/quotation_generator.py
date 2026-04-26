"""Quotation document generator.

Reads the active Word template (a .docx, which is a ZIP of XML files), fills in
client/order/BOM/terms data, and writes a new .docx. Fully self-contained — no
external scripts required.

Word saves text in `<w:r>` (run) / `<w:t>` (text) chunks, and often splits what
looks like a single sentence or placeholder into multiple runs because of minor
formatting differences introduced while the template was being authored. For
example `[ST-QO-XXXX-YYYY]` is stored as three runs: `[ST`, `-QO-`, `-XXXX-YYYY]`.

To reliably substitute values we first **consolidate** the runs in paragraphs
that contain our known placeholders — collapsing them into a single run whose
text we can then find-and-replace with simple string ops or regex.

v1.4 additions:
  - Bank Details section appended after the totals, before the page footer.
  - Expanded signature block (contact name, title, phone, email, website,
    social links) appended right after Bank Details.
  - Both sections are driven by admin-editable settings (`bank_details` and
    `company_signature`) so Waleed can refine the values from the UI without
    regenerating the .docx template itself.
"""
import io
import re
import copy
import zipfile
from datetime import datetime
from pathlib import Path
from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
ROW_FILLS = ["FFFFFF", "EAF5FC"]

DEFAULT_TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "templates" / "quotation_template.docx"


# ─────────────────────────────────────────────────────────────────────────────
# Helpers: text consolidation & replacement
# ─────────────────────────────────────────────────────────────────────────────
def _paragraph_text(p) -> str:
    return "".join((t.text or "") for t in p.findall(f".//{{{W}}}t"))


def _consolidate_paragraph(p) -> None:
    runs = p.findall(f"{{{W}}}r")
    if len(runs) <= 1:
        if runs:
            ts = runs[0].findall(f"{{{W}}}t")
            if len(ts) > 1:
                ts[0].text = "".join((t.text or "") for t in ts)
                for extra in ts[1:]:
                    runs[0].remove(extra)
        return

    full_text = "".join((t.text or "") for r in runs for t in r.findall(f"{{{W}}}t"))
    first = runs[0]
    for child in list(first):
        if not child.tag.endswith("}rPr"):
            first.remove(child)
    t = etree.SubElement(first, f"{{{W}}}t")
    t.text = full_text
    if full_text.startswith(" ") or full_text.endswith(" "):
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    for r in runs[1:]:
        p.remove(r)


def _consolidate_placeholder_paragraphs(root) -> None:
    markers = (
        "[Client / Recipient Name]", "[Attn: Contact Person]",
        "[Address Line]", "[City, Country]",
        "[Document Subject", "[DD Month YYYY]",
        "[ST-", "[ST", "Ref. No.",
        "Payment Terms:", "Currency & Pricing:", "Currency &amp; Pricing:",
        "VAT: Prices are", "Delivery / Timeline:",
        "Validity:", "Warranty / Support:",
        "[Subtotal]", "[VAT Amount]", "[Grand Total]",
    )
    for p in root.findall(f".//{{{W}}}p"):
        txt = _paragraph_text(p)
        if any(m in txt for m in markers):
            _consolidate_paragraph(p)


def _replace_in_paragraph_text(p, pattern: str, replacement: str, use_regex: bool = False) -> bool:
    runs = p.findall(f"{{{W}}}r")
    if not runs:
        return False
    ts = runs[0].findall(f"{{{W}}}t")
    if not ts:
        return False
    t = ts[0]
    original = t.text or ""
    if use_regex:
        new, n = re.subn(pattern, replacement, original)
        if n:
            t.text = new
            return True
        return False
    if pattern in original:
        t.text = original.replace(pattern, replacement)
        return True
    return False


def _replace_text(root, placeholder: str, value: str):
    for t in root.findall(f".//{{{W}}}t"):
        if t.text and placeholder in t.text:
            t.text = t.text.replace(placeholder, value)


def _replace_in_paragraphs(root, pattern: str, replacement: str, use_regex: bool = False):
    for p in root.findall(f".//{{{W}}}p"):
        _replace_in_paragraph_text(p, pattern, replacement, use_regex=use_regex)


# ─────────────────────────────────────────────────────────────────────────────
# Items-table row builders
# ─────────────────────────────────────────────────────────────────────────────
def _set_single_text(tc, text: str):
    paras = tc.findall(f"{{{W}}}p")
    if not paras:
        return
    p = paras[0]
    for extra in paras[1:]:
        tc.remove(extra)
    _consolidate_paragraph(p)
    runs = p.findall(f"{{{W}}}r")
    if runs:
        ts = runs[0].findall(f"{{{W}}}t")
        if ts:
            ts[0].text = text
            if text.startswith(" ") or text.endswith(" "):
                ts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            return
    r = etree.SubElement(p, f"{{{W}}}r")
    t = etree.SubElement(r, f"{{{W}}}t")
    t.text = text


def _set_description_cell(tc, item_name: str, item_desc: str):
    paras = tc.findall(f"{{{W}}}p")
    while len(paras) < 2:
        etree.SubElement(tc, f"{{{W}}}p")
        paras = tc.findall(f"{{{W}}}p")

    p0 = paras[0]
    _consolidate_paragraph(p0)
    runs0 = p0.findall(f"{{{W}}}r")
    if runs0 and runs0[0].findall(f"{{{W}}}t"):
        runs0[0].findall(f"{{{W}}}t")[0].text = item_name
    else:
        r = etree.SubElement(p0, f"{{{W}}}r")
        rpr = etree.SubElement(r, f"{{{W}}}rPr")
        etree.SubElement(rpr, f"{{{W}}}b")
        t = etree.SubElement(r, f"{{{W}}}t"); t.text = item_name

    p1 = paras[1]
    _consolidate_paragraph(p1)
    runs1 = p1.findall(f"{{{W}}}r")
    if runs1 and runs1[0].findall(f"{{{W}}}t"):
        t = runs1[0].findall(f"{{{W}}}t")[0]
        t.text = item_desc
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    else:
        r = etree.SubElement(p1, f"{{{W}}}r")
        rpr = etree.SubElement(r, f"{{{W}}}rPr")
        color = etree.SubElement(rpr, f"{{{W}}}color"); color.set(f"{{{W}}}val", "787474")
        sz = etree.SubElement(rpr, f"{{{W}}}sz"); sz.set(f"{{{W}}}val", "18")
        t = etree.SubElement(r, f"{{{W}}}t"); t.text = item_desc
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")

    for extra in tc.findall(f"{{{W}}}p")[2:]:
        tc.remove(extra)


def _build_item_row(template_tr, row_index: int, item: dict, currency: str):
    new_tr = copy.deepcopy(template_tr)
    fill = ROW_FILLS[row_index % 2]
    for shd in new_tr.findall(f".//{{{W}}}shd"):
        shd.set(f"{{{W}}}fill", fill)

    cells = new_tr.findall(f"{{{W}}}tc")
    if len(cells) < 5:
        raise RuntimeError(f"Items-table row has {len(cells)} cells, expected ≥ 5")

    _set_single_text(cells[0], str(row_index + 1))
    _set_description_cell(cells[1], item["item"], item["description"])
    _set_single_text(cells[2], str(item["qty"]))
    _set_single_text(cells[3], f"{currency} {item['unit_price']:,.2f}")
    _set_single_text(cells[4], f"{currency} {item['total']:,.2f}")
    return new_tr


# ─────────────────────────────────────────────────────────────────────────────
# Bank-details + signature block builders (v1.4)
# ─────────────────────────────────────────────────────────────────────────────
def _mk_para(text: str, *, bold: bool = False, size_pt: float | None = None,
             color_hex: str | None = None, space_before: int | None = None) -> etree._Element:
    """Build a new <w:p> element containing a single <w:r><w:t>.

    `size_pt` is in points (Word uses half-points in XML, so we multiply by 2).
    """
    p = etree.Element(f"{{{W}}}p")
    if space_before is not None:
        ppr = etree.SubElement(p, f"{{{W}}}pPr")
        spacing = etree.SubElement(ppr, f"{{{W}}}spacing")
        spacing.set(f"{{{W}}}before", str(space_before))
    r = etree.SubElement(p, f"{{{W}}}r")
    rpr = etree.SubElement(r, f"{{{W}}}rPr")
    if bold:
        etree.SubElement(rpr, f"{{{W}}}b")
        etree.SubElement(rpr, f"{{{W}}}bCs")
    if size_pt is not None:
        sz = etree.SubElement(rpr, f"{{{W}}}sz"); sz.set(f"{{{W}}}val", str(int(size_pt * 2)))
        szcs = etree.SubElement(rpr, f"{{{W}}}szCs"); szcs.set(f"{{{W}}}val", str(int(size_pt * 2)))
    if color_hex:
        c = etree.SubElement(rpr, f"{{{W}}}color"); c.set(f"{{{W}}}val", color_hex)
    t = etree.SubElement(r, f"{{{W}}}t")
    t.text = text
    if text.startswith(" ") or text.endswith(" "):
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    return p


def _append_bank_and_signature(root, bank: dict, sig: dict) -> None:
    """Append the Bank Details section + signature block to the end of the
    document body (just before the final ``<w:sectPr>``). Layout mirrors the
    authoritative Office Network Offer - ST-QO-1002V2-2026.docx template.

    Bank details block renders:

        Bank Details
        Bank Name: CIB – Commercial International Bank
        Account Name: STARK TECHNOLOGY
        Account Number: EGP: 100034241397   |   USD: 100063969618
        IBAN: EGP: EG11…      |   USD: EG24…
        SWIFT / BIC: CIBEEGCX

    Signature block renders:

        We appreciate your trust in Stark Technology…

        Best regards,
        Sales Department
        Stark Technology
        ✉ sales@starktechnology.net
        🌐 …   in …   f …   X …   ◼ …   (social line)

    Admin overrides (from AppSetting rows) are layered onto the defaults in
    app/defaults.py, so missing values never blank the output.
    """
    from app.defaults import DEFAULT_BANK_DETAILS, DEFAULT_COMPANY_SIGNATURE

    # Overlay admin-provided dicts onto the hardcoded defaults so any missing
    # field falls back to the real template value rather than empty string.
    def _merge(defaults, override):
        m = dict(defaults)
        if override:
            for k, v in override.items():
                if v in (None, ""): continue
                if k == "socials":
                    if isinstance(v, list) and v: m[k] = v
                else:
                    m[k] = v
        return m

    bank = _merge(DEFAULT_BANK_DETAILS, bank or {})
    sig  = _merge(DEFAULT_COMPANY_SIGNATURE, sig or {})

    body = root.find(f"{{{W}}}body")
    if body is None:
        return
    sectpr = body.find(f"{{{W}}}sectPr")

    new_elements: list[etree._Element] = []

    # ── Thank-you line (two blank lines before) ────────────────────────────
    new_elements.append(_mk_para(
        "We appreciate your trust in Stark Technology and look forward to serving you. "
        "Please do not hesitate to contact us for any clarification or further discussion.",
        size_pt=10.5, space_before=400,
    ))

    # ── Bank Details heading + key:value lines ─────────────────────────────
    new_elements.append(_mk_para(
        "Bank Details", bold=True, size_pt=12, color_hex="1F4E79", space_before=400,
    ))

    def _line(label: str, value: str):
        """Render 'Label: value' with the label in bold."""
        if not value:
            return
        p = etree.Element(f"{{{W}}}p")
        r1 = etree.SubElement(p, f"{{{W}}}r")
        rpr1 = etree.SubElement(r1, f"{{{W}}}rPr")
        etree.SubElement(rpr1, f"{{{W}}}b")
        t1 = etree.SubElement(r1, f"{{{W}}}t"); t1.text = f"{label}: "
        t1.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        r2 = etree.SubElement(p, f"{{{W}}}r")
        t2 = etree.SubElement(r2, f"{{{W}}}t"); t2.text = str(value)
        new_elements.append(p)

    # Build the dual-currency account/IBAN lines the way the template does.
    egp_acc = bank.get("account_number_egp") or ""
    usd_acc = bank.get("account_number_usd") or ""
    egp_iban = bank.get("iban_egp") or ""
    usd_iban = bank.get("iban_usd") or ""

    account_number_line = bank.get("account_number") or ""
    if egp_acc or usd_acc:
        parts = []
        if egp_acc: parts.append(f"EGP: {egp_acc}")
        if usd_acc: parts.append(f"USD: {usd_acc}")
        account_number_line = "   |   ".join(parts)

    iban_line = bank.get("iban") or ""
    if egp_iban or usd_iban:
        parts = []
        if egp_iban: parts.append(f"EGP: {egp_iban}")
        if usd_iban: parts.append(f"USD: {usd_iban}")
        iban_line = "   |   ".join(parts)

    _line("Bank Name",      bank.get("bank_name", ""))
    _line("Account Name",   bank.get("account_name", ""))
    _line("Branch",         bank.get("branch", ""))
    _line("Account Number", account_number_line)
    _line("IBAN",           iban_line)
    _line("SWIFT / BIC",    bank.get("swift", ""))

    # ── Signature block ────────────────────────────────────────────────────
    new_elements.append(_mk_para("Best regards,", size_pt=10.5, space_before=400))

    contact_name  = sig.get("contact_name")  or "Sales Department"
    contact_title = sig.get("contact_title") or "Stark Technology"
    new_elements.append(_mk_para(contact_name, bold=True, size_pt=11))
    new_elements.append(_mk_para(contact_title, size_pt=10, color_hex="595959"))

    # Contact line: email + phone + website (matches the template's
    # "✉ sales@starktechnology.net" line and the header's phone/website).
    phone   = sig.get("phone")   or ""
    email   = sig.get("email")   or ""
    website = sig.get("website") or ""
    parts = []
    if email:   parts.append(f"✉ {email}")
    if phone:   parts.append(f"📞 {phone}")
    if website: parts.append(f"🌐 {website}")
    if parts:
        new_elements.append(_mk_para("   ".join(parts), size_pt=9.5, color_hex="1F4E79"))

    # Social links: one line, Unicode glyph · URL pairs.
    _glyph = {
        "website":   "🌐",
        "linkedin":  "in",
        "facebook":  "f",
        "x":         "𝕏",
        "twitter":   "𝕏",
        "instagram": "◼",
    }
    social_parts = []
    for link in sig.get("socials", []) or []:
        url = (link.get("url") or "").strip()
        if not url:
            continue
        platform = (link.get("platform") or "").lower()
        glyph = _glyph.get(platform, "•")
        social_parts.append(f"{glyph} {url}")
    if social_parts:
        new_elements.append(_mk_para("   ".join(social_parts), size_pt=8.5, color_hex="595959"))

    # Insert all new elements just before <w:sectPr>
    if sectpr is not None:
        idx = list(body).index(sectpr)
        for i, el in enumerate(new_elements):
            body.insert(idx + i, el)
    else:
        for el in new_elements:
            body.append(el)


# ─────────────────────────────────────────────────────────────────────────────
# Core XML processor
# ─────────────────────────────────────────────────────────────────────────────
def _process_document_xml(xml_bytes: bytes, ctx: dict, items: list, totals: dict, currency: str,
                          bank_details: dict | None, company_signature: dict | None) -> bytes:
    root = etree.fromstring(xml_bytes)

    _consolidate_placeholder_paragraphs(root)

    _replace_text(root, "[Client / Recipient Name]", ctx["client_name"])
    _replace_text(root, "[Attn: Contact Person]",     f"Attn: {ctx['attn']}" if ctx["attn"] else "")
    _replace_text(root, "[Address Line]",             ctx["address"])
    _replace_text(root, "[City, Country]",            ctx["city"])
    _replace_text(root, "[DD Month YYYY]",            ctx["issue_date"])
    _replace_text(root, "[Document Subject / Title Here]", ctx["subject"])

    _replace_in_paragraphs(
        root,
        pattern=r"\[ST[^\]]*\]",
        replacement=ctx["reference"],
        use_regex=True,
    )

    def _safe_repl(val: str) -> str:
        return r"\g<1>" + val.replace("\\", "\\\\")

    _replace_in_paragraphs(root,
        pattern=r"(Payment Terms:\s*)\[[^\]]*\]",
        replacement=_safe_repl(ctx["payment_terms"]), use_regex=True)
    _replace_in_paragraphs(root,
        pattern=r"(Currency\s*&(?:amp;)?\s*Pricing:\s*)\[[^\]]*\]",
        replacement=_safe_repl(ctx["currency_pricing"]), use_regex=True)
    _replace_in_paragraphs(root,
        pattern=r"(Delivery\s*/\s*Timeline:\s*)\[[^\]]*\]",
        replacement=_safe_repl(ctx["delivery_timeline"]), use_regex=True)
    _replace_in_paragraphs(root,
        pattern=r"(Warranty\s*/\s*Support:\s*)\[[^\]]*\]",
        replacement=_safe_repl(ctx["warranty_support"]), use_regex=True)

    if ctx["vat_phrase"] in ("inclusive", "exclusive"):
        _replace_text(root, "[inclusive / exclusive]", ctx["vat_phrase"])
    else:
        _replace_in_paragraphs(
            root,
            pattern=r"Prices are \[[^\]]*\] of VAT at 14%\.",
            replacement="VAT at 14% is applied as indicated per line item in the price schedule above.",
            use_regex=True,
        )
    _replace_text(root, "[X]", str(ctx["validity_days"]))

    tables = root.findall(f".//{{{W}}}tbl")
    if len(tables) < 2:
        raise RuntimeError("Template is missing the pricing table (expected ≥ 2 tables).")
    items_tbl = tables[1]
    all_rows = items_tbl.findall(f"{{{W}}}tr")
    if len(all_rows) < 5:
        raise RuntimeError(f"Pricing table has {len(all_rows)} rows; expected ≥ 5")

    template_tr = copy.deepcopy(all_rows[1])
    for r in all_rows[1:-3]:
        items_tbl.remove(r)

    subtotal_tr = items_tbl.findall(f"{{{W}}}tr")[1]
    insert_idx  = list(items_tbl).index(subtotal_tr)
    for idx, item in enumerate(items):
        new_tr = _build_item_row(template_tr, idx, item, currency)
        items_tbl.insert(insert_idx + idx, new_tr)

    _replace_text(root, "[Subtotal]",    f"{currency} {totals['subtotal']:,.2f}")
    _replace_text(root, "[VAT Amount]",  f"{currency} {totals['vat_amount']:,.2f}")
    _replace_text(root, "[Grand Total]", f"{currency} {totals['grand_total']:,.2f}")

    # v1.4.1: The template itself now contains the Bank Details section
    # (with dual-currency EGP/USD account & IBAN lines) and the full signature
    # block (icons + hyperlinks for email, website, LinkedIn, Facebook,
    # Instagram, X). If the admin overrides bank_details or company_signature
    # via Admin → Settings, those custom values are applied by placeholder
    # replacement below — no runtime append needed.
    #
    # Replace any bank/signature placeholders the admin might still use.
    if bank_details:
        _replace_text(root, "[Bank Name]",      bank_details.get("bank_name", ""))
        _replace_text(root, "[Account Name]",   bank_details.get("account_name", ""))
        _replace_text(root, "[Account Number]", bank_details.get("account_number", ""))
        _replace_text(root, "[IBAN]",           bank_details.get("iban", ""))
        _replace_text(root, "[SWIFT]",          bank_details.get("swift", ""))

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────
def generate_quotation_docx(
    *,
    bom_items: list[dict],
    client_name: str,
    attn: str,
    attn_email: str,
    address: str,
    city: str,
    reference: str,
    subject: str,
    prepared_by: str,
    payment_terms: str,
    currency_pricing: str,
    vat: str,
    delivery_timeline: str,
    validity: str,
    warranty_support: str,
    currency: str = "EGP",
    vat_rate: float = 0.14,
    template_path: Path | None = None,
    bank_details: dict | None = None,
    company_signature: dict | None = None,
) -> tuple[bytes, dict]:
    """Generate a quotation .docx and return (bytes, totals_dict).

    `bank_details` and `company_signature` are the admin-configured blocks
    rendered at the end of the document (v1.4). Both are optional; if omitted
    the generator still produces a valid doc without the new sections.
    """
    tpl = Path(template_path) if template_path else DEFAULT_TEMPLATE_PATH
    if not tpl.exists():
        raise FileNotFoundError(f"Quotation template not found: {tpl}")

    items_norm = []
    subtotal_net   = 0.0
    total_vat      = 0.0
    total_gross    = 0.0
    vat_statuses: set[str] = set()

    for i in bom_items:
        qty   = int(i.get("qty") or 1)
        price = float(i.get("unit_price") or 0.0)
        status = str(i.get("vat_status") or "exclusive").lower()
        if status not in ("inclusive", "exclusive"):
            status = "exclusive"
        vat_statuses.add(status)

        line_raw = qty * price
        if status == "inclusive":
            line_gross = line_raw
            line_net   = line_raw / (1.0 + vat_rate)
            line_vat   = line_gross - line_net
        else:
            line_net   = line_raw
            line_vat   = line_raw * vat_rate
            line_gross = line_net + line_vat

        subtotal_net += line_net
        total_vat    += line_vat
        total_gross  += line_gross

        items_norm.append({
            "item":        str(i.get("item") or "").strip(),
            "description": str(i.get("description") or "").strip(),
            "qty":         qty,
            "unit_price":  price,
            "total":       line_gross,
            "vat_status":  status,
        })

    subtotal_net = round(subtotal_net, 2)
    total_vat    = round(total_vat, 2)
    total_gross  = round(total_gross, 2)
    totals = {"subtotal": subtotal_net, "vat_amount": total_vat, "grand_total": total_gross}

    if vat_statuses == {"inclusive"}:
        vat_phrase = "inclusive"
    elif vat_statuses == {"exclusive"}:
        vat_phrase = "exclusive"
    elif len(vat_statuses) == 0:
        vat_phrase = "inclusive" if "inclusive" in (vat or "").lower() else "exclusive"
    else:
        vat_phrase = "applied as indicated per item"

    ctx = {
        "client_name":       client_name or "[Client Name]",
        "attn":              attn or "",
        "address":           address or "",
        "city":              city or "",
        "reference":         reference,
        "issue_date":        datetime.now().strftime("%d %B %Y"),
        "doc_type":          "Quotation Offer",
        "prepared_by":       prepared_by or "Sales Department",
        "subject":           subject,
        "payment_terms":     payment_terms,
        "currency_pricing":  currency_pricing,
        "vat_phrase":        vat_phrase,
        "delivery_timeline": delivery_timeline,
        "validity_days":     validity,
        "warranty_support":  warranty_support,
    }

    out_buf = io.BytesIO()
    with zipfile.ZipFile(tpl, "r") as zin:
        with zipfile.ZipFile(out_buf, "w", zipfile.ZIP_DEFLATED) as zout:
            for name in zin.namelist():
                data = zin.read(name)
                if name == "word/document.xml":
                    data = _process_document_xml(
                        data, ctx, items_norm, totals, (currency or "EGP").upper(),
                        bank_details=bank_details,
                        company_signature=company_signature,
                    )
                zout.writestr(name, data)

    return out_buf.getvalue(), totals


def safe_filename(parts: list[str], ext: str = ".docx") -> str:
    joined = "-".join(p for p in parts if p)
    cleaned = re.sub(r"[^A-Za-z0-9._\- ]+", "", joined).strip().replace(" ", "_")
    return cleaned + ext
