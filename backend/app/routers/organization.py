"""Multi-sites : une enseigne (organization) regroupe plusieurs restaurants."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user, require_roles
from ..models import Category, Dish, Ingredient, Organization, RecipeLine, Restaurant, User
from ..schemas import BranchIn, OrganizationIn
from ..security import create_token
from ..services import stats

router = APIRouter(prefix="/api/organization", tags=["multi-sites"])


def _org_id(db: Session, user: User) -> int | None:
    return db.get(Restaurant, user.restaurant_id).organization_id


def _owner(user: User = Depends(current_user)) -> User:
    if user.role != "owner":
        raise HTTPException(403, "Réservé au propriétaire de l’enseigne")
    return user


@router.get("")
def get_org(user: User = Depends(current_user), db: Session = Depends(get_db)):
    oid = _org_id(db, user)
    if oid is None:
        r = db.get(Restaurant, user.restaurant_id)
        return {"organization": None, "is_owner": False,
                "branches": [{"id": r.id, "name": r.name, "current": True}]}
    org = db.get(Organization, oid)
    branches = db.scalars(select(Restaurant).where(Restaurant.organization_id == oid).order_by(Restaurant.id)).all()
    return {"organization": {"id": org.id, "name": org.name}, "is_owner": user.role == "owner",
            "branches": [{"id": b.id, "name": b.name, "current": b.id == user.restaurant_id} for b in branches]}


@router.post("", status_code=201)
def create_org(data: OrganizationIn, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    if user.role != "manager":
        raise HTTPException(403, "Réservé au gérant du restaurant")
    resto = db.get(Restaurant, user.restaurant_id)
    if resto.organization_id is not None:
        raise HTTPException(409, "Ce restaurant appartient déjà à une enseigne")
    org = Organization(name=data.name)
    db.add(org)
    db.flush()
    resto.organization_id = org.id
    db_user = db.get(User, user.id)
    db_user.role = "owner"
    db.commit()
    return {"access_token": create_token(db_user), "token_type": "bearer",
            "user": {"id": db_user.id, "name": db_user.name, "email": db_user.email, "role": "owner",
                     "restaurant_id": db_user.restaurant_id}}


@router.post("/branches", status_code=201)
def add_branch(data: BranchIn, user: User = Depends(_owner), db: Session = Depends(get_db)):
    src = db.get(Restaurant, user.restaurant_id)
    branch = Restaurant(name=data.name, organization_id=src.organization_id, currency=src.currency,
                        language=src.language)
    db.add(branch)
    db.flush()
    if data.copy_menu:
        cats = {c.id: Category(restaurant_id=branch.id, name=c.name)
                for c in db.scalars(select(Category).where(Category.restaurant_id == src.id))}
        db.add_all(cats.values())
        ings = {i.id: Ingredient(restaurant_id=branch.id, name=i.name, unit=i.unit, stock=0,
                                 alert_threshold=i.alert_threshold, unit_cost=i.unit_cost)
                for i in db.scalars(select(Ingredient).where(Ingredient.restaurant_id == src.id))}
        db.add_all(ings.values())
        db.flush()
        for d in db.scalars(select(Dish).where(Dish.restaurant_id == src.id)):
            nd = Dish(restaurant_id=branch.id, name=d.name, price=d.price, available=d.available,
                      category_id=cats[d.category_id].id if d.category_id in cats else None)
            db.add(nd)
            db.flush()
            for l in d.recipe:
                nd.recipe.append(RecipeLine(ingredient_id=ings[l.ingredient_id].id, quantity=l.quantity))
    db.commit()
    return {"id": branch.id, "name": branch.name}


@router.get("/overview")
def overview(days: int = Query(1, ge=1, le=90), user: User = Depends(_owner), db: Session = Depends(get_db)):
    oid = _org_id(db, user)
    rows = []
    for b in db.scalars(select(Restaurant).where(Restaurant.organization_id == oid).order_by(Restaurant.id)):
        s = stats(db, b.id, days)
        rows.append({"id": b.id, "name": b.name, "revenue": s["revenue"], "gross_margin": s["gross_margin"],
                     "orders_count": s["orders_count"], "avg_ticket": s["avg_ticket"],
                     "low_stock": len(s["low_stock"]), "late_orders": len(s["late_orders"])})
    return {"period_days": days, "branches": rows,
            "totals": {"revenue": sum(r["revenue"] for r in rows), "gross_margin": sum(r["gross_margin"] for r in rows),
                       "orders_count": sum(r["orders_count"] for r in rows)}}


@router.post("/switch/{rid}")
def switch(rid: int, user: User = Depends(_owner), db: Session = Depends(get_db)):
    target = db.get(Restaurant, rid)
    oid = _org_id(db, user)
    if not target or oid is None or target.organization_id != oid:
        raise HTTPException(403, "Ce site n’appartient pas à votre enseigne")
    return {"access_token": create_token(user, rid), "token_type": "bearer",
            "user": {"id": user.id, "name": user.name, "email": user.email, "role": "owner", "restaurant_id": rid}}
