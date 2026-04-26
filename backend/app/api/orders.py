"""Order + BOM + stage API.

Workflow stages (fixed order):
    bom → send_offer → approval → delivery → invoice

An order is COMPLETED iff all 5 stages are marked completed.
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.database import get_db
from app.models import Order, BOMItem, OrderStage, OrderStatus, User
from app.models.order import STAGE_KEYS
from app.schemas import (
    OrderCreate, OrderUpdate, OrderRead, OrderListItem,
    BOMItemIn, StageUpdate,
)
from app.api.deps import get_current_user, require_permission

router = APIRouter(prefix="/orders", tags=["orders"])


def _stage_label(key: str) -> str:
    return {
        "bom":        "BOM",
        "send_offer": "Send Offer",
        "approval":   "Approval",
        "delivery":   "Delivery",
        "invoice":    "Invoice",
    }.get(key, key)


def _seed_stages(order: Order):
    for i, key in enumerate(STAGE_KEYS):
        order.stages.append(OrderStage(stage_key=key, position=i, is_completed=False))


def _recompute_status(order: Order):
    order.status = (
        OrderStatus.COMPLETED
        if all(s.is_completed for s in order.stages)
        else OrderStatus.IN_PROGRESS
    )


def _replace_bom(order: Order, new_items: list[BOMItemIn]):
    order.bom_items.clear()
    for i, payload in enumerate(new_items):
        order.bom_items.append(BOMItem(
            position=i,
            item=payload.item,
            part_number=payload.part_number,
            description=payload.description,
            qty=payload.qty,
            supplier=payload.supplier,
            unit_cost=payload.unit_cost,
            unit_price=payload.unit_price,
            vat_status=payload.vat_status,
            notes=payload.notes,
        ))


# ─────────────────────────────────────────────────────────────────────────────
# List / Filter / Create
# ─────────────────────────────────────────────────────────────────────────────
@router.get("", response_model=list[OrderListItem])
def list_orders(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    client: Optional[str] = Query(None, description="Filter: client name contains (case-insensitive)"),
    status: Optional[OrderStatus] = Query(None, description="Filter: order status"),
    q: Optional[str] = Query(None, description="Generic search across name / client"),
):
    query = db.query(Order)
    if client:
        query = query.filter(Order.client_name.ilike(f"%{client}%"))
    if status:
        query = query.filter(Order.status == status)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Order.name.ilike(like), Order.client_name.ilike(like)))
    orders = query.order_by(Order.created_at.desc()).all()

    return [
        OrderListItem(
            id=o.id, name=o.name, client_name=o.client_name,
            status=o.status, created_at=o.created_at, updated_at=o.updated_at,
            stages_completed=sum(1 for s in o.stages if s.is_completed),
            stages_total=len(o.stages) or len(STAGE_KEYS),
        )
        for o in orders
    ]


@router.post("", response_model=OrderRead)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("orders.create")),
):
    order = Order(
        name=payload.name,
        client_name=payload.client_name,
        client_attention_name=payload.client_attention_name,
        client_attention_email=payload.client_attention_email,
        client_address=payload.client_address,
        client_city=payload.client_city,
        currency=payload.currency,
        created_by_id=user.id,
    )
    _seed_stages(order)
    _replace_bom(order, payload.bom_items)
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


# ─────────────────────────────────────────────────────────────────────────────
# Retrieve / Update / Delete a single order
# ─────────────────────────────────────────────────────────────────────────────
@router.get("/{order_id}", response_model=OrderRead)
def get_order(order_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")
    return o


@router.patch("/{order_id}", response_model=OrderRead)
def update_order(
    order_id: int,
    payload: OrderUpdate,
    db: Session = Depends(get_db),
    _=Depends(require_permission("orders.edit")),
):
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")
    for field in ("name", "client_name", "client_attention_name", "client_attention_email",
                  "client_address", "client_city", "currency"):
        val = getattr(payload, field)
        if val is not None:
            setattr(o, field, val)
    if payload.bom_items is not None:
        _replace_bom(o, payload.bom_items)
    o.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(o)
    return o


@router.delete("/{order_id}")
def delete_order(order_id: int, db: Session = Depends(get_db),
                 user: User = Depends(require_permission("orders.delete"))):
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")
    db.delete(o)
    db.commit()
    return {"ok": True}


# ─────────────────────────────────────────────────────────────────────────────
# Stages (the 5-step progress)
# ─────────────────────────────────────────────────────────────────────────────
@router.patch("/{order_id}/stages/{stage_key}")
def update_stage(
    order_id: int,
    stage_key: str,
    payload: StageUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("stages.update")),
):
    if stage_key not in STAGE_KEYS:
        raise HTTPException(status_code=422, detail=f"Invalid stage key; must be one of {STAGE_KEYS}")
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")
    stage = next((s for s in o.stages if s.stage_key == stage_key), None)
    if not stage:
        raise HTTPException(status_code=404, detail="Stage not found on this order")

    stage.is_completed = payload.is_completed
    stage.completed_at = datetime.utcnow() if payload.is_completed else None
    stage.completed_by_id = user.id if payload.is_completed else None

    _recompute_status(o)
    o.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(o)
    return {"ok": True, "order_status": o.status.value, "stage": stage.stage_key, "completed": stage.is_completed}
