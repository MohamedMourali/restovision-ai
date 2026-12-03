from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import current_user, require_roles
from ..models import Customer, LoyaltyTransaction, Order, User
from ..schemas import CustomerIn

router = APIRouter(prefix="/api", tags=["fidélité"])


def cust_out(c: Customer) -> dict:
    return {"id": c.id, "name": c.name, "phone": c.phone, "points": c.points, "visits": c.visits,
            "reward_value": c.points * settings.point_value_millimes}


def _get(db: Session, user: User, cid: int) -> Customer:
    c = db.get(Customer, cid)
    if not c or c.restaurant_id != user.restaurant_id:
        raise HTTPException(404, "Client introuvable")
    return c


@router.get("/loyalty/rules")
def rules(user: User = Depends(current_user)):
    return {"points_per_dt": settings.points_per_dt, "point_value_millimes": settings.point_value_millimes}


@router.get("/customers")
def list_customers(q: str = "", user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(Customer).where(Customer.restaurant_id == user.restaurant_id)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Customer.name.ilike(like), Customer.phone.ilike(like)))
    return [cust_out(c) for c in db.scalars(stmt.order_by(Customer.name).limit(50))]


@router.post("/customers", status_code=201)
def create_customer(data: CustomerIn, user: User = Depends(require_roles("waiter", "cashier")),
                    db: Session = Depends(get_db)):
    if not data.consent:
        raise HTTPException(422, "Le consentement du client est obligatoire")
    if db.scalar(select(Customer).where(Customer.restaurant_id == user.restaurant_id, Customer.phone == data.phone)):
        raise HTTPException(409, "Un client avec ce téléphone existe déjà")
    c = Customer(restaurant_id=user.restaurant_id, name=data.name, phone=data.phone, consent=True)
    db.add(c)
    db.commit()
    return cust_out(c)


@router.get("/customers/{cid}")
def get_customer(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _get(db, user, cid)
    tx = db.scalars(select(LoyaltyTransaction).where(LoyaltyTransaction.customer_id == cid)
                    .order_by(LoyaltyTransaction.id.desc()).limit(50))
    return {**cust_out(c), "transactions": [{"points": t.points, "reason": t.reason, "order_id": t.order_id,
                                             "created_at": t.created_at.isoformat()} for t in tx]}


@router.delete("/customers/{cid}", status_code=204)
def erase_customer(cid: int, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    """Droit à l'effacement : supprime le client et son historique de points."""
    c = _get(db, user, cid)
    db.execute(update(Order).where(Order.customer_id == cid).values(customer_id=None))
    db.query(LoyaltyTransaction).filter(LoyaltyTransaction.customer_id == cid).delete()
    db.delete(c)
    db.commit()
