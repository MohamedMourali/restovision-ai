from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user, require_roles
from ..models import Ingredient, Purchase, StockMovement, Supplier, User
from ..schemas import AdjustIn, IngredientIn, IngredientPatch, PurchaseIn, SupplierIn
from ..services import ingredient_out
from ..ws import manager

router = APIRouter(prefix="/api", tags=["stock"])


def _ing(db: Session, user: User, iid: int) -> Ingredient:
    i = db.get(Ingredient, iid)
    if not i or i.restaurant_id != user.restaurant_id:
        raise HTTPException(404, "Ingrédient introuvable")
    return i


@router.get("/ingredients")
def ingredients(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Ingredient).where(Ingredient.restaurant_id == user.restaurant_id).order_by(Ingredient.name)
    return [ingredient_out(i) for i in db.scalars(q)]


@router.post("/ingredients", status_code=201)
def create_ingredient(data: IngredientIn, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    i = Ingredient(restaurant_id=user.restaurant_id, **data.model_dump())
    db.add(i)
    db.flush()
    if data.stock:
        db.add(StockMovement(restaurant_id=user.restaurant_id, ingredient_id=i.id, type="ajustement",
                             quantity=data.stock, reference="initial"))
    db.commit()
    return ingredient_out(i)


@router.patch("/ingredients/{iid}")
def update_ingredient(iid: int, data: IngredientPatch, user: User = Depends(require_roles()),
                      db: Session = Depends(get_db)):
    i = _ing(db, user, iid)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(i, k, v)
    db.commit()
    return ingredient_out(i)


@router.post("/ingredients/{iid}/purchase", status_code=201)
def purchase(iid: int, data: PurchaseIn, user: User = Depends(require_roles("cashier")),
             db: Session = Depends(get_db)):
    i = _ing(db, user, iid)
    if data.supplier_id:
        s = db.get(Supplier, data.supplier_id)
        if not s or s.restaurant_id != user.restaurant_id:
            raise HTTPException(422, "Fournisseur inconnu")
    # coût unitaire = moyenne pondérée entre le stock existant et l'achat
    new_cost = data.total_cost / data.quantity
    total_qty = i.stock + data.quantity
    i.unit_cost = (i.stock * i.unit_cost + data.total_cost) / total_qty if total_qty else new_cost
    i.stock = round(i.stock + data.quantity, 6)
    db.add(Purchase(restaurant_id=user.restaurant_id, supplier_id=data.supplier_id, ingredient_id=i.id,
                    quantity=data.quantity, total_cost=data.total_cost))
    db.add(StockMovement(restaurant_id=user.restaurant_id, ingredient_id=i.id, type="achat",
                         quantity=data.quantity, reference="purchase"))
    db.commit()
    manager.publish(user.restaurant_id, "stock.updated", {"id": i.id})
    return ingredient_out(i)


@router.post("/ingredients/{iid}/adjust")
def adjust(iid: int, data: AdjustIn, user: User = Depends(require_roles("cashier")), db: Session = Depends(get_db)):
    i = _ing(db, user, iid)
    if i.stock + data.quantity < 0:
        raise HTTPException(409, "Le stock ne peut pas devenir négatif")
    i.stock = round(i.stock + data.quantity, 6)
    db.add(StockMovement(restaurant_id=user.restaurant_id, ingredient_id=i.id, type=data.type,
                         quantity=data.quantity, reference="manual"))
    db.commit()
    manager.publish(user.restaurant_id, "stock.updated", {"id": i.id})
    return ingredient_out(i)


@router.get("/ingredients/{iid}/movements")
def movements(iid: int, user: User = Depends(require_roles("cashier")), db: Session = Depends(get_db)):
    _ing(db, user, iid)
    q = select(StockMovement).where(StockMovement.ingredient_id == iid).order_by(StockMovement.id.desc()).limit(100)
    return [{"id": m.id, "type": m.type, "quantity": m.quantity, "reference": m.reference,
             "created_at": m.created_at.isoformat()} for m in db.scalars(q)]


@router.get("/suppliers")
def suppliers(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"id": s.id, "name": s.name, "contact": s.contact}
            for s in db.scalars(select(Supplier).where(Supplier.restaurant_id == user.restaurant_id))]


@router.post("/suppliers", status_code=201)
def create_supplier(data: SupplierIn, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    s = Supplier(restaurant_id=user.restaurant_id, **data.model_dump())
    db.add(s)
    db.commit()
    return {"id": s.id, "name": s.name, "contact": s.contact}
