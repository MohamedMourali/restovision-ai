import io

import segno
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import current_user, require_roles
from ..models import DiningTable, User
from ..schemas import TableIn, TableStatusIn
from ..ws import manager

router = APIRouter(prefix="/api/tables", tags=["tables"])


def _out(t: DiningTable) -> dict:
    return {"id": t.id, "number": t.number, "capacity": t.capacity, "zone": t.zone, "status": t.status}


def _get(db: Session, user: User, tid: int) -> DiningTable:
    t = db.get(DiningTable, tid)
    if not t or t.restaurant_id != user.restaurant_id:
        raise HTTPException(404, "Table introuvable")
    return t


@router.get("")
def list_tables(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(DiningTable).where(DiningTable.restaurant_id == user.restaurant_id).order_by(DiningTable.number)
    return [_out(t) for t in db.scalars(q)]


@router.post("", status_code=201)
def create_table(data: TableIn, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    if db.scalar(select(DiningTable).where(DiningTable.restaurant_id == user.restaurant_id,
                                           DiningTable.number == data.number)):
        raise HTTPException(409, "Ce numéro de table existe déjà")
    t = DiningTable(restaurant_id=user.restaurant_id, **data.model_dump())
    db.add(t)
    db.commit()
    return _out(t)


@router.patch("/{tid}/status")
def set_status(tid: int, data: TableStatusIn, user: User = Depends(require_roles("waiter", "cashier")),
               db: Session = Depends(get_db)):
    t = _get(db, user, tid)
    t.status = data.status
    db.commit()
    manager.publish(user.restaurant_id, "table.updated", {"id": t.id})
    return _out(t)


@router.delete("/{tid}", status_code=204)
def delete_table(tid: int, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    t = _get(db, user, tid)
    try:
        db.delete(t)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "Table utilisée par des commandes")


@router.get("/{tid}/qr")
def qr(tid: int, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    t = _get(db, user, tid)
    url = f"{settings.public_url}/menu.html?r={user.restaurant_id}&t={t.id}"
    buf = io.BytesIO()
    segno.make(url, error="m").save(buf, kind="svg", scale=8, border=2)
    return Response(buf.getvalue(), media_type="image/svg+xml")
