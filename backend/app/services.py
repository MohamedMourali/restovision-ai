"""Logique métier : commandes, stock, statistiques."""
import math
import time
from collections import defaultdict
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import (Customer, DiningTable, Dish, Ingredient, LoyaltyTransaction, Order, OrderItem, Payment,
                     StockMovement, utcnow)
from .security import ADMIN_ROLES
from .ws import manager

ACTIVE = ("recue", "preparation", "prete", "servie")


def local_now():
    """Heure locale du restaurant (naïve), d'après UTC_OFFSET_MINUTES."""
    return utcnow() + timedelta(minutes=settings.utc_offset_minutes)


# ---------- sérialisation ----------
def dish_cost(d: Dish) -> float:
    return sum(l.quantity * l.ingredient.unit_cost for l in d.recipe)


def dish_out(d: Dish) -> dict:
    cost = round(dish_cost(d))
    return {
        "id": d.id, "name": d.name, "price": d.price, "category_id": d.category_id,
        "available": d.available, "cost": cost,
        "margin_pct": round((d.price - cost) / d.price * 100, 1) if d.price else 0.0,
        "recipe": [{"ingredient_id": l.ingredient_id, "ingredient_name": l.ingredient.name,
                    "unit": l.ingredient.unit, "quantity": l.quantity} for l in d.recipe],
    }


def ingredient_out(i: Ingredient) -> dict:
    return {"id": i.id, "name": i.name, "unit": i.unit, "stock": round(i.stock, 3),
            "alert_threshold": i.alert_threshold, "unit_cost": i.unit_cost,
            "low": i.stock <= i.alert_threshold}


def order_total(o: Order) -> int:
    return sum(i.quantity * i.unit_price for i in o.items)


def _iso(dt):
    return dt.isoformat() if dt else None


def order_out(o: Order) -> dict:
    waiting = 0
    if o.status in ("recue", "preparation"):
        waiting = int((utcnow() - o.created_at).total_seconds() // 60)
    return {
        "id": o.id, "table_id": o.table_id, "table_number": o.table.number, "status": o.status,
        "created_at": _iso(o.created_at), "ready_at": _iso(o.ready_at),
        "served_at": _iso(o.served_at), "paid_at": _iso(o.paid_at),
        "total": order_total(o), "discount": o.discount, "net": order_total(o) - o.discount,
        "customer_id": o.customer_id, "waiting_minutes": waiting, "late": waiting >= settings.late_minutes,
        "items": [{"id": i.id, "dish_id": i.dish_id, "dish_name": i.dish.name, "quantity": i.quantity,
                   "unit_price": i.unit_price, "note": i.note} for i in o.items],
    }


# ---------- limitation simple pour les endpoints publics ----------
_hits: dict[str, list[float]] = defaultdict(list)


def rate_limit(key: str, limit: int = 20, window: int = 60) -> None:
    now = time.time()
    hits = [t for t in _hits[key] if now - t < window]
    if len(hits) >= limit:
        raise HTTPException(429, "Trop de requêtes, réessayez dans un instant")
    hits.append(now)
    _hits[key] = hits


# ---------- commandes ----------
def _move(db: Session, rid: int, ing: Ingredient, qty: float, typ: str, ref: str) -> None:
    db.add(StockMovement(restaurant_id=rid, ingredient_id=ing.id, type=typ, quantity=qty, reference=ref))


def create_order(db: Session, rid: int, table_id: int, items: list, waiter_id: int | None = None) -> Order:
    table = db.get(DiningTable, table_id)
    if not table or table.restaurant_id != rid:
        raise HTTPException(404, "Table introuvable")
    merged: dict[int, dict] = {}
    for it in items:
        e = merged.setdefault(it.dish_id, {"qty": 0, "note": it.note})
        e["qty"] += it.quantity
    dishes = {d.id: d for d in db.scalars(select(Dish).where(Dish.restaurant_id == rid, Dish.id.in_(merged.keys())))}
    for did in merged:
        if did not in dishes or not dishes[did].available:
            raise HTTPException(422, f"Plat indisponible ou inconnu (id {did})")
    need: dict[int, float] = defaultdict(float)
    for did, e in merged.items():
        for l in dishes[did].recipe:
            need[l.ingredient_id] += l.quantity * e["qty"]
    ings = {i.id: i for i in db.scalars(
        select(Ingredient).where(Ingredient.id.in_(need.keys())).with_for_update())} if need else {}
    short = [ings[k].name for k, q in need.items() if ings[k].stock < q - 1e-9]
    if short:
        raise HTTPException(409, "Stock insuffisant : " + ", ".join(short))
    order = Order(restaurant_id=rid, table_id=table.id, waiter_id=waiter_id, status="recue")
    for did, e in merged.items():
        order.items.append(OrderItem(dish_id=did, quantity=e["qty"], unit_price=dishes[did].price, note=e["note"]))
    db.add(order)
    db.flush()
    for k, q in need.items():
        ings[k].stock = round(ings[k].stock - q, 6)
        _move(db, rid, ings[k], -q, "consommation", f"order:{order.id}")
    table.status = "occupee"
    db.commit()
    db.refresh(order)
    manager.publish(rid, "order.created", {"id": order.id})
    manager.publish(rid, "table.updated", {"id": table.id})
    return order


STATUS_FLOW = {"recue": ("preparation", "annulee"), "preparation": ("prete",), "prete": ("servie",)}
STATUS_ROLES = {"preparation": {"cook"}, "prete": {"cook"}, "servie": {"waiter"}, "annulee": {"waiter"}}


def change_status(db: Session, order: Order, new: str, role: str) -> Order:
    if new not in STATUS_FLOW.get(order.status, ()):
        raise HTTPException(409, f"Transition impossible : {order.status} → {new}")
    if role not in ADMIN_ROLES and role not in STATUS_ROLES[new]:
        raise HTTPException(403, "Droits insuffisants pour ce changement de statut")
    if new == "prete":
        order.ready_at = utcnow()
    elif new == "servie":
        order.served_at = utcnow()
    elif new == "annulee":
        for it in order.items:
            for l in it.dish.recipe:
                ing = db.get(Ingredient, l.ingredient_id)
                ing.stock = round(ing.stock + l.quantity * it.quantity, 6)
                _move(db, order.restaurant_id, ing, l.quantity * it.quantity, "annulation", f"order:{order.id}")
        _free_table_if_idle(db, order, "libre")
    order.status = new
    db.commit()
    manager.publish(order.restaurant_id, "order.updated", {"id": order.id, "status": new})
    return order


def _free_table_if_idle(db: Session, order: Order, new_state: str = "a_nettoyer") -> None:
    open_orders = db.scalars(select(Order).where(
        Order.table_id == order.table_id, Order.id != order.id, Order.status.in_(ACTIVE))).all()
    if not open_orders:
        order.table.status = new_state
        manager.publish(order.restaurant_id, "table.updated", {"id": order.table_id})


def pay_order(db: Session, order: Order, method: str, customer_id: int | None = None,
              redeem_points: int = 0) -> Order:
    if order.status != "servie":
        raise HTTPException(409, "Seule une commande servie peut être encaissée")
    total = order_total(order)
    customer = None
    if customer_id is not None:
        customer = db.get(Customer, customer_id)
        if not customer or customer.restaurant_id != order.restaurant_id:
            raise HTTPException(404, "Client introuvable")
    if redeem_points and not customer:
        raise HTTPException(422, "Un client est requis pour utiliser des points")
    discount = used = 0
    if redeem_points:
        if customer.points < redeem_points:
            raise HTTPException(409, "Points insuffisants")
        discount = min(redeem_points * settings.point_value_millimes, total)
        used = math.ceil(discount / settings.point_value_millimes)
    net = total - discount
    order.status = "payee"
    order.paid_at = utcnow()
    order.discount = discount
    db.add(Payment(order_id=order.id, amount=net, method=method))
    if customer:
        earned = (net // 1000) * settings.points_per_dt
        customer.points += earned - used
        customer.visits += 1
        order.customer_id = customer.id
        if earned:
            db.add(LoyaltyTransaction(restaurant_id=order.restaurant_id, customer_id=customer.id,
                                      order_id=order.id, points=earned, reason="gain"))
        if used:
            db.add(LoyaltyTransaction(restaurant_id=order.restaurant_id, customer_id=customer.id,
                                      order_id=order.id, points=-used, reason="utilisation"))
    _free_table_if_idle(db, order)
    db.commit()
    manager.publish(order.restaurant_id, "order.updated", {"id": order.id, "status": "payee"})
    return order


# ---------- statistiques ----------
def stats(db: Session, rid: int, days: int = 1) -> dict:
    off = timedelta(minutes=settings.utc_offset_minutes)
    since = local_now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1) - off
    orders = db.scalars(select(Order).where(
        Order.restaurant_id == rid, Order.created_at >= since, Order.status != "annulee")).all()
    paid = [o for o in orders if o.status == "payee"]
    revenue = sum(order_total(o) - o.discount for o in paid)
    cogs = round(sum(i.quantity * dish_cost(i.dish) for o in paid for i in o.items))
    top: dict[str, dict] = {}
    by_hour = [0] * 24
    for o in orders:
        by_hour[(o.created_at + off).hour] += 1
        for i in o.items:
            t = top.setdefault(i.dish.name, {"name": i.dish.name, "quantity": 0, "revenue": 0})
            t["quantity"] += i.quantity
            t["revenue"] += i.quantity * i.unit_price
    tables = db.scalars(select(DiningTable).where(DiningTable.restaurant_id == rid)).all()
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == rid)).all()
    ingredients = db.scalars(select(Ingredient).where(Ingredient.restaurant_id == rid)).all()
    active = db.scalars(select(Order).where(Order.restaurant_id == rid, Order.status.in_(("recue", "preparation")))).all()
    return {
        "period_days": days, "revenue": revenue, "cogs": cogs, "gross_margin": revenue - cogs,
        "orders_count": len(orders), "paid_count": len(paid),
        "avg_ticket": round(revenue / len(paid)) if paid else 0,
        "tables_total": len(tables), "tables_occupied": sum(1 for t in tables if t.status == "occupee"),
        "top_dishes": sorted(top.values(), key=lambda x: -x["quantity"])[:5],
        "orders_by_hour": by_hour,
        "low_stock": [ingredient_out(i) for i in ingredients if i.stock <= i.alert_threshold],
        "late_orders": [order_out(o) for o in active if order_out(o)["late"]],
        "dish_margins": sorted(({"name": d.name, "price": d.price, "cost": dish_out(d)["cost"],
                                 "margin_pct": dish_out(d)["margin_pct"]} for d in dishes),
                               key=lambda x: -x["margin_pct"]),
    }
