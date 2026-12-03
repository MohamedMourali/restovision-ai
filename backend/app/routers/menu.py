from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user, require_roles
from ..models import Category, DiningTable, Dish, Ingredient, RecipeLine, Restaurant, User
from ..schemas import CategoryIn, DishIn, DishPatch, OrderIn, RecipeLineIn
from ..services import create_order, dish_out, order_out, rate_limit

router = APIRouter(prefix="/api", tags=["menu"])


def _set_recipe(db: Session, rid: int, dish: Dish, lines: list[RecipeLineIn]) -> None:
    ids = {l.ingredient_id for l in lines}
    found = set(db.scalars(select(Ingredient.id).where(Ingredient.restaurant_id == rid, Ingredient.id.in_(ids))))
    if ids - found:
        raise HTTPException(422, "Ingrédient inconnu dans la recette")
    dish.recipe.clear()
    db.flush()
    merged: dict[int, float] = {}
    for l in lines:
        merged[l.ingredient_id] = merged.get(l.ingredient_id, 0) + l.quantity
    for iid, q in merged.items():
        dish.recipe.append(RecipeLine(ingredient_id=iid, quantity=q))


def _dish(db: Session, user: User, did: int) -> Dish:
    d = db.get(Dish, did)
    if not d or d.restaurant_id != user.restaurant_id:
        raise HTTPException(404, "Plat introuvable")
    return d


@router.get("/categories")
def categories(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name} for c in db.scalars(select(Category).where(Category.restaurant_id == user.restaurant_id))]


@router.post("/categories", status_code=201)
def create_category(data: CategoryIn, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    c = Category(restaurant_id=user.restaurant_id, name=data.name)
    db.add(c)
    db.commit()
    return {"id": c.id, "name": c.name}


@router.get("/dishes")
def dishes(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Dish).where(Dish.restaurant_id == user.restaurant_id).order_by(Dish.name)
    return [dish_out(d) for d in db.scalars(q)]


@router.post("/dishes", status_code=201)
def create_dish(data: DishIn, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    d = Dish(restaurant_id=user.restaurant_id, name=data.name, price=data.price,
             category_id=data.category_id, available=data.available)
    db.add(d)
    db.flush()
    _set_recipe(db, user.restaurant_id, d, data.recipe)
    db.commit()
    db.refresh(d)
    return dish_out(d)


@router.patch("/dishes/{did}")
def update_dish(did: int, data: DishPatch, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    d = _dish(db, user, did)
    patch = data.model_dump(exclude_unset=True)
    recipe = patch.pop("recipe", None)
    for k, v in patch.items():
        setattr(d, k, v)
    if recipe is not None:
        _set_recipe(db, user.restaurant_id, d, data.recipe)
    db.commit()
    db.refresh(d)
    return dish_out(d)


@router.delete("/dishes/{did}", status_code=204)
def delete_dish(did: int, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    d = _dish(db, user, did)
    try:
        db.delete(d)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "Plat déjà commandé : désactivez-le plutôt")


# ---------- menu public (QR code) ----------
@router.get("/public/{rid}/menu")
def public_menu(rid: int, request: Request, db: Session = Depends(get_db)):
    rate_limit(f"menu:{request.client.host}", limit=60)
    resto = db.get(Restaurant, rid)
    if not resto:
        raise HTTPException(404, "Restaurant introuvable")
    cats = db.scalars(select(Category).where(Category.restaurant_id == rid)).all()
    ds = db.scalars(select(Dish).where(Dish.restaurant_id == rid, Dish.available.is_(True)).order_by(Dish.name)).all()
    return {
        "restaurant": {"id": resto.id, "name": resto.name, "currency": resto.currency},
        "categories": [{"id": c.id, "name": c.name} for c in cats],
        "dishes": [{"id": d.id, "name": d.name, "price": d.price, "category_id": d.category_id,
                    "in_stock": all(l.ingredient.stock >= l.quantity for l in d.recipe)} for d in ds],
    }


@router.post("/public/{rid}/tables/{tid}/orders", status_code=201)
def public_order(rid: int, tid: int, data: OrderIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(f"order:{request.client.host}", limit=10)
    if data.table_id != tid:
        raise HTTPException(422, "Table incohérente")
    order = create_order(db, rid, tid, data.items)
    return {"id": order.id, "status": order.status, "total": order_out(order)["total"]}
