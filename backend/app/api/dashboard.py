"""Dashboard analytics — filterable by client name and status."""
from typing import Optional
from collections import Counter
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import Order, OrderStatus, Quotation
from app.models.order import STAGE_KEYS
from app.api.deps import get_current_user

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def dashboard_summary(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
    client: Optional[str] = Query(None),
    status: Optional[OrderStatus] = Query(None),
):
    q = db.query(Order)
    if client:
        q = q.filter(Order.client_name.ilike(f"%{client}%"))
    if status:
        q = q.filter(Order.status == status)
    orders = q.all()

    total        = len(orders)
    in_progress  = sum(1 for o in orders if o.status == OrderStatus.IN_PROGRESS)
    completed    = sum(1 for o in orders if o.status == OrderStatus.COMPLETED)

    # Orders per stage (how many orders have each stage completed)
    by_stage = {k: 0 for k in STAGE_KEYS}
    for o in orders:
        for s in o.stages:
            if s.is_completed and s.stage_key in by_stage:
                by_stage[s.stage_key] += 1

    # Top clients by order count
    clients_counter = Counter(o.client_name for o in orders)
    top_clients = [{"client": c, "orders": n} for c, n in clients_counter.most_common(10)]

    # Quotation counts
    quotation_count = db.query(func.count(Quotation.id)).scalar() or 0

    # Monthly order volume (last 12 months)
    from datetime import datetime, timedelta
    cutoff = datetime.utcnow() - timedelta(days=365)
    monthly = Counter()
    for o in orders:
        if o.created_at >= cutoff:
            key = o.created_at.strftime("%Y-%m")
            monthly[key] += 1
    monthly_series = [{"month": m, "orders": monthly[m]} for m in sorted(monthly.keys())]

    return {
        "totals": {
            "total": total,
            "in_progress": in_progress,
            "completed": completed,
            "quotations_generated": quotation_count,
        },
        "by_stage": by_stage,
        "top_clients": top_clients,
        "monthly_series": monthly_series,
        "filters_applied": {"client": client, "status": status.value if status else None},
    }


@router.get("/clients")
def list_clients(db: Session = Depends(get_db), _=Depends(get_current_user)):
    """Distinct client names for the filter dropdown."""
    rows = db.query(Order.client_name).distinct().order_by(Order.client_name).all()
    return [r[0] for r in rows]
