"""Prévisions de base : moyennes par jour de semaine et rythme de consommation du stock.
Volontairement simple et explicable ; à remplacer par un vrai modèle quand l'historique le permet."""
from collections import defaultdict
from datetime import datetime, time, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import require_roles
from ..models import Ingredient, Order, Reservation, StockMovement, User, utcnow
from ..services import local_now, order_total

router = APIRouter(prefix="/api", tags=["prévisions"])


def compute_forecast(db: Session, rid: int) -> dict:
    off = timedelta(minutes=settings.utc_offset_minutes)
    today = local_now().date()
    tomorrow = today + timedelta(days=1)
    start_utc = datetime.combine(today - timedelta(days=28), time.min) - off
    orders = db.scalars(select(Order).where(Order.restaurant_id == rid, Order.created_at >= start_utc,
                                            Order.status != "annulee")).all()
    by_date: dict = defaultdict(list)
    for o in orders:
        by_date[(o.created_at + off).date()].append(o)
    same = [tomorrow - timedelta(days=7 * k) for k in range(1, 5)]
    ref = [d for d in same if d in by_date] or sorted(by_date)
    out = {"method": "moyennes par jour de semaine (baseline)", "history_days": len(by_date),
           "confidence": "faible" if len(ref) < 2 else "moyenne", "date": tomorrow.isoformat(),
           "expected_orders": 0, "orders_by_hour": [0.0] * 24, "dishes": [], "ingredients": [],
           "sales_trend_pct": None, "reservations_covers": 0}

    res = db.scalars(select(Reservation).where(
        Reservation.restaurant_id == rid, Reservation.status == "confirmee",
        Reservation.starts_at >= datetime.combine(tomorrow, time.min),
        Reservation.starts_at < datetime.combine(tomorrow + timedelta(days=1), time.min))).all()
    out["reservations_covers"] = sum(r.party_size for r in res)

    dishes: dict[int, dict] = {}
    if ref:
        n = len(ref)
        out["expected_orders"] = round(sum(len(by_date[d]) for d in ref) / n, 1)
        hours = [0.0] * 24
        for d in ref:
            for o in by_date[d]:
                hours[(o.created_at + off).hour] += 1 / n
            for o in by_date[d]:
                for i in o.items:
                    e = dishes.setdefault(i.dish_id, {"name": i.dish.name, "qty": 0.0, "dish": i.dish})
                    e["qty"] += i.quantity / n
        out["orders_by_hour"] = [round(h, 2) for h in hours]
        out["dishes"] = sorted(({"name": e["name"], "expected_qty": round(e["qty"], 1)} for e in dishes.values()),
                               key=lambda x: -x["expected_qty"])

    # rythme de consommation du stock sur 14 jours
    since = utcnow() - timedelta(days=14)
    moves = db.scalars(select(StockMovement).where(
        StockMovement.restaurant_id == rid, StockMovement.created_at >= since,
        StockMovement.type.in_(("consommation", "annulation")))).all()
    net: dict[int, float] = defaultdict(float)
    for m in moves:
        net[m.ingredient_id] -= m.quantity
    span = max(1, min(14, (utcnow() - min((m.created_at for m in moves), default=utcnow())).days + 1))
    need_tomorrow: dict[int, float] = defaultdict(float)
    for e in dishes.values():
        for l in e["dish"].recipe:
            need_tomorrow[l.ingredient_id] += l.quantity * e["qty"]
    ings = db.scalars(select(Ingredient).where(Ingredient.restaurant_id == rid)).all()
    rows = []
    for i in ings:
        avg = max(0.0, net.get(i.id, 0.0)) / span
        days_left = round(i.stock / avg, 1) if avg > 0 else None
        rows.append({"id": i.id, "name": i.name, "unit": i.unit, "stock": round(i.stock, 3),
                     "avg_daily": round(avg, 3), "days_left": days_left,
                     "tomorrow_need": round(need_tomorrow.get(i.id, 0.0), 3),
                     "suggested_purchase": round(max(0.0, avg * 7 - i.stock), 2)})
    rows.sort(key=lambda r: (r["days_left"] is None, r["days_left"] if r["days_left"] is not None else 0))
    out["ingredients"] = rows

    # tendance des ventes : 7 derniers jours vs 7 jours précédents
    def rev(a, b):
        return sum(order_total(o) - o.discount for d, lst in by_date.items() if b <= d <= a
                   for o in lst if o.status == "payee")
    last7, prev7 = rev(today, today - timedelta(days=6)), rev(today - timedelta(days=7), today - timedelta(days=13))
    out["sales_trend_pct"] = round((last7 - prev7) / prev7 * 100, 1) if prev7 else None
    return out


@router.get("/forecast")
def forecast(user: User = Depends(require_roles("cashier")), db: Session = Depends(get_db)):
    return compute_forecast(db, user.restaurant_id)
