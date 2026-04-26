"""BOM-related helpers: Excel upload and column schema for the frontend.

The BOM Excel template has these columns (order doesn't matter — the parser
looks them up by header name):

    ITEM | Part Number | Description | QTY |
    Unit Price (Our Cost) | Total (Our Cost) |
    Unit Price (End User) | Total (End User) |
    VAT Status | Supplier Name
"""
import io
import re
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import openpyxl

from app.database import get_db
from app.models import AppSetting
from app.api.deps import require_permission

router = APIRouter(prefix="/bom", tags=["bom"])

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "templates" / "bom_template.xlsx"


# ─────────────────────────────────────────────────────────────────────────────
# Header → internal key mapping (case / space / punctuation insensitive)
# ─────────────────────────────────────────────────────────────────────────────
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())

HEADER_ALIASES = {
    "item":        ["item"],
    "part_number": ["partnumber", "partno", "pn", "part"],
    "description": ["description", "desc"],
    "qty":         ["qty", "quantity"],
    "unit_cost":   ["unitpriceourcost", "ourcostunit", "ourcost", "unitcost"],
    "unit_price":  ["unitpriceenduser", "enduserunit", "enduser", "unitprice"],
    "vat_status":  ["vatstatus", "vat"],
    "supplier":    ["suppliername", "supplier"],
    # Total columns are formulas in the sheet — we compute totals ourselves.
}


def _normalize_vat(v) -> str:
    s = _norm(v)
    if not s:
        return "exclusive"
    if s.startswith("inc") or "including" in s:
        return "inclusive"
    if s.startswith("exc") or "excluding" in s:
        return "exclusive"
    return "exclusive"


# ─────────────────────────────────────────────────────────────────────────────
@router.get("/columns")
def get_bom_columns(db: Session = Depends(get_db), _=Depends(require_permission("orders.edit", "orders.create"))):
    row = db.query(AppSetting).filter(AppSetting.key == "bom_columns").first()
    return row.value if row else []


@router.get("/template")
def download_bom_template(_=Depends(require_permission("orders.edit", "orders.create"))):
    """Let Procurement download the empty BOM Template.xlsx so they can fill
    it in offline and upload it back."""
    if not TEMPLATE_PATH.exists():
        raise HTTPException(status_code=500, detail="BOM template file is missing on the server")
    return FileResponse(
        path=str(TEMPLATE_PATH),
        filename="BOM Template.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.post("/import-excel")
async def import_excel(file: UploadFile = File(...), _=Depends(require_permission("orders.edit", "orders.create"))):
    """Parse an uploaded BOM Excel file and return rows as JSON.

    The parser looks up columns by header name (case/space/punctuation
    insensitive) so the template can be re-ordered without breaking.
    """
    if not file.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=422, detail="Must be an .xlsx file")

    content = await file.read()
    try:
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Could not read Excel file: {e}")

    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    try:
        header_row = next(rows_iter)
    except StopIteration:
        return {"items": []}

    # Build {internal_key: column_index} by matching header labels.
    col_map: dict[str, int] = {}
    for idx, cell in enumerate(header_row):
        norm = _norm(cell)
        for key, aliases in HEADER_ALIASES.items():
            if norm in aliases and key not in col_map:
                col_map[key] = idx

    if not col_map:
        raise HTTPException(
            status_code=422,
            detail=("Could not find any recognized column headers. "
                    "Please use the Stark BOM Template — download it from the Import button."),
        )

    def pick(row, key, default=None):
        i = col_map.get(key)
        return row[i] if i is not None and i < len(row) else default

    items = []
    errors: list[str] = []
    for rno, row in enumerate(rows_iter, start=2):
        # Skip fully blank rows
        if row is None or not any(c is not None and str(c).strip() != "" for c in row):
            continue

        item_code   = str(pick(row, "item")        or "").strip()
        part_number = str(pick(row, "part_number") or "").strip()
        description = str(pick(row, "description") or "").strip()
        supplier    = str(pick(row, "supplier")    or "").strip()
        vat_status  = _normalize_vat(pick(row, "vat_status"))

        # Skip subtotal / total rows (they have no ITEM or Description)
        if not item_code and not description:
            continue

        try:
            qty = int(float(pick(row, "qty") or 0))
        except (TypeError, ValueError):
            qty = 0

        def _money(v):
            try:
                return float(v) if v not in (None, "") else 0.0
            except (TypeError, ValueError):
                return 0.0

        unit_cost  = _money(pick(row, "unit_cost"))
        unit_price = _money(pick(row, "unit_price"))

        # Validation: supplier is mandatory per company policy
        if not supplier:
            errors.append(f"Row {rno}: Supplier Name is required (item: '{item_code or description[:30]}')")

        items.append({
            "item":        item_code,
            "part_number": part_number,
            "description": description,
            "qty":         qty if qty > 0 else 1,
            "supplier":    supplier,
            "unit_cost":   unit_cost,
            "unit_price":  unit_price,
            "vat_status":  vat_status,
            "notes":       "",
        })

    return {"items": items, "warnings": errors}
