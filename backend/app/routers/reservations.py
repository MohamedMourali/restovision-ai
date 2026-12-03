from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import current_user, require_roles
from ..models import DiningTable, Reservation, Restaurant, User
from ..schemas import PublicReservationIn, ReservationIn, ReservationStatusIn
from ..services import local_now, rate_limit
from ..ws import manager

router = APIRouter(prefix="/api", tags=["reservations"])
ACTIVE_RES = ("confirmee", "arrivee")


def local_naive(dt: datetime) -> datetime:
    """Une date avec fuseau est convertie en heure locale ; une date naïve est déjà locale."""
    if dt.tzinfo:
        return dt.astimezone(timezone.utc).replace(tzinfo=None) + timedelta(minutes=settings.utc_offset_minutes)
    return dt


def res_out(r: Reservation) -> dict:
    return {"id": r.id, "table_id": r.table_id, "table_number": r.table.number if r.table else None,
            "customer_name": r.customer_name, "phone": r.phone, "party_size": r.party_size,
            "starts_at": r.starts_at.isoformat(), "duration_min": r.duration_min, "status": r.status,
            "notes": r.notes}


def is_free(db: Session, table_id: int, start: datetime, end: datetime) -> bool:
    q = select(Reservation).where(Reservation.table_id == table_id, Reservation.status.in_(ACTIVE_RES),
                                  Reservation.starts_at < end, Reservation.starts_at > start - timedelta(minutes=480))
    return not any(r.starts_at + timedelta(minutes=r.duration_min) > start for r in db.scalars(q))


def free_tables(db: Session, rid: int, party: int, start: datetime, minutes: int) -> list[DiningTable]:
    end = start + timedelta(minutes=minutes)
    q = select(DiningTable).where(DiningTable.restaurant_id == rid, DiningTable.capacity >= party) \
        .order_by(DiningTable.capacity, DiningTable.number)
    return [t for t in db.scalars(q) if is_free(db, t.id, start, end)]


def book(db: Session, rid: int, data, table_id: int | None, notes: str = "") -> Reservation:
    start = local_naive(data.starts_at)
    if start < local_now() - timedelta(minutes=15):
        raise HTTPException(422, "La date de réservation est passée")
    free = free_tables(db, rid, data.party_size, start, data.duration_min)
    if table_id is not None:
        table = db.get(DiningTable, table_id)
        if not table or table.restaurant_id != rid:
            raise HTTPException(404, "Table introuvable")
        if table.capacity < data.party_size:
            raise HTTPException(409, "Table trop petite pour ce groupe")
        if table.id not in {t.id for t in free}:
            raise HTTPException(409, "Table déjà réservée sur ce créneau")
    else:
        if not free:
            raise HTTPException(409, "Aucune table disponible sur ce créneau")
        table = free[0]
    r = Reservation(restaurant_id=rid, table_id=table.id, customer_name=data.customer_name, phone=data.phone,
                    party_size=data.party_size, starts_at=start, duration_min=data.duration_min, notes=notes)
    db.add(r)
    db.commit()
    db.refresh(r)
    manager.publish(rid, "reservation.created", {"id": r.id})
    return r


@router.get("/reservations")
def list_reservations(day: date | None = Query(None, alias="date"), user: User = Depends(current_user),
                      db: Session = Depends(get_db)):
    d = day or local_now().date()
    start = datetime.combine(d, time.min)
    q = select(Reservation).where(Reservation.restaurant_id == user.restaurant_id,
                                  Reservation.starts_at >= start, Reservation.starts_at < start + timedelta(days=1)) \
        .order_by(Reservation.starts_at)
    return [res_out(r) for r in db.scalars(q)]


@router.get("/reservations/availability")
def availability(party_size: int = Query(ge=1, le=50), starts_at: datetime = Query(),
                 duration_min: int = Query(90, ge=15, le=480), user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    free = free_tables(db, user.restaurant_id, party_size, local_naive(starts_at), duration_min)
    return [{"id": t.id, "number": t.number, "capacity": t.capacity} for t in free]


@router.post("/reservations", status_code=201)
def create_reservation(data: ReservationIn, user: User = Depends(require_roles("waiter")),
                       db: Session = Depends(get_db)):
    return res_out(book(db, user.restaurant_id, data, data.table_id, data.notes))


@router.patch("/reservations/{res_id}/status")
def set_status(res_id: int, data: ReservationStatusIn, user: User = Depends(require_roles("waiter")),
               db: Session = Depends(get_db)):
    r = db.get(Reservation, res_id)
    if not r or r.restaurant_id != user.restaurant_id:
        raise HTTPException(404, "Réservation introuvable")
    if r.status not in ACTIVE_RES:
        raise HTTPException(409, "Réservation déjà clôturée")
    r.status = data.status
    if data.status == "arrivee" and r.table:
        r.table.status = "occupee"
        manager.publish(user.restaurant_id, "table.updated", {"id": r.table_id})
    db.commit()
    manager.publish(user.restaurant_id, "reservation.updated", {"id": r.id})
    return res_out(r)


@router.post("/public/{rid}/reservations", status_code=201)
def public_reservation(rid: int, data: PublicReservationIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(f"resa:{request.client.host}", limit=5, window=600)
    if not db.get(Restaurant, rid):
        raise HTTPException(404, "Restaurant introuvable")
    r = book(db, rid, data, None)
    return {"id": r.id, "starts_at": r.starts_at.isoformat(), "party_size": r.party_size, "status": r.status}
