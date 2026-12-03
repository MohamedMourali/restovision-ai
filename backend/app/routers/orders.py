from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user, require_roles
from ..models import Order, User
from ..schemas import OrderIn, PayIn, StatusIn
from ..services import ACTIVE, change_status, create_order, order_out, pay_order

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _get(db: Session, user: User, oid: int) -> Order:
    o = db.get(Order, oid)
    if not o or o.restaurant_id != user.restaurant_id:
        raise HTTPException(404, "Commande introuvable")
    return o


@router.get("")
def list_orders(status: str | None = None, active: bool = False, user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    q = select(Order).where(Order.restaurant_id == user.restaurant_id)
    if active:
        q = q.where(Order.status.in_(ACTIVE))
    elif status:
        q = q.where(Order.status.in_(status.split(",")))
    q = q.order_by(Order.created_at.desc()).limit(200)
    return [order_out(o) for o in db.scalars(q)]


@router.post("", status_code=201)
def new_order(data: OrderIn, user: User = Depends(require_roles("waiter")), db: Session = Depends(get_db)):
    return order_out(create_order(db, user.restaurant_id, data.table_id, data.items, user.id))


@router.get("/{oid}")
def get_order(oid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return order_out(_get(db, user, oid))


@router.patch("/{oid}/status")
def set_status(oid: int, data: StatusIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return order_out(change_status(db, _get(db, user, oid), data.status, user.role))


@router.post("/{oid}/pay")
def pay(oid: int, data: PayIn, user: User = Depends(require_roles("cashier")), db: Session = Depends(get_db)):
    return order_out(pay_order(db, _get(db, user, oid), data.method, data.customer_id, data.redeem_points))
