"""Données de démonstration : python -m app.seed"""
from sqlalchemy import select

from .config import settings
from .database import Base, SessionLocal, engine
from datetime import timedelta

from .models import (Category, Customer, DiningTable, Dish, Ingredient, RecipeLine, Reservation, Restaurant,
                     Supplier, User)
from .services import local_now
from .security import hash_password

ING = [  # nom, unité, stock, seuil, coût (millimes/unité)
    ("Semoule", "kg", 12, 3, 2500), ("Poisson", "kg", 6, 2, 22000), ("Œufs", "pièce", 60, 20, 400),
    ("Thon", "kg", 3, 1, 30000), ("Poulet", "kg", 8, 3, 9000), ("Pâte à pizza", "kg", 5, 2, 3000),
    ("Fromage", "kg", 4, 1.5, 14000), ("Légumes", "kg", 10, 3, 3000),
]
DISHES = [  # nom, prix (millimes), catégorie, recette {ingrédient: quantité}
    ("Couscous au poisson", 18000, "Plats", {"Semoule": .15, "Poisson": .2, "Légumes": .2}),
    ("Brik à l’œuf", 5000, "Entrées", {"Œufs": 1, "Thon": .04}),
    ("Salade méchouia", 6000, "Entrées", {"Légumes": .25}),
    ("Poulet grillé", 16000, "Plats", {"Poulet": .35, "Légumes": .15}),
    ("Pizza au fromage", 12000, "Plats", {"Pâte à pizza": .25, "Fromage": .15}),
]
STAFF = [("Salma Serveuse", "serveur@demo.tn", "waiter"), ("Karim Cuisinier", "cuisine@demo.tn", "cook"),
         ("Nour Caissière", "caisse@demo.tn", "cashier")]


def seed_demo(db) -> Restaurant:
    resto = Restaurant(name="Restaurant Démo")
    db.add(resto)
    db.flush()
    rid = resto.id
    db.add(User(restaurant_id=rid, name="Gérant Démo", email="demo@restovision.tn",
                password_hash=hash_password("demo1234"), role="manager"))
    for n, e, r in STAFF:
        db.add(User(restaurant_id=rid, name=n, email=e, password_hash=hash_password("demo1234"), role=r))
    for i in range(1, 9):
        db.add(DiningTable(restaurant_id=rid, number=i, capacity=2 if i < 5 else 4))
    cats = {n: Category(restaurant_id=rid, name=n) for n in ("Entrées", "Plats")}
    db.add_all(cats.values())
    ings = {n: Ingredient(restaurant_id=rid, name=n, unit=u, stock=s, alert_threshold=t, unit_cost=c)
            for n, u, s, t, c in ING}
    db.add_all(ings.values())
    db.add(Supplier(restaurant_id=rid, name="Marché central", contact="+216 00 000 000"))
    db.add_all([Customer(restaurant_id=rid, name="Amel Trabelsi", phone="20111222", points=120, visits=4),
                Customer(restaurant_id=rid, name="Youssef Ben Ali", phone="50333444", points=35, visits=2)])
    db.flush()
    for n, p, c, rec in DISHES:
        d = Dish(restaurant_id=rid, name=n, price=p, category_id=cats[c].id)
        db.add(d)
        db.flush()
        for ing, q in rec.items():
            d.recipe.append(RecipeLine(ingredient_id=ings[ing].id, quantity=q))
    db.flush()
    db.add(Reservation(restaurant_id=rid, table_id=db.query(DiningTable).filter_by(restaurant_id=rid, number=5).one().id,
                       customer_name="Famille Gharbi", phone="22555666", party_size=4,
                       starts_at=(local_now() + timedelta(days=1)).replace(hour=20, minute=0, second=0, microsecond=0)))
    db.commit()
    return resto


if __name__ == "__main__":
    if settings.auto_create_tables:
        Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == "demo@restovision.tn")):
            print("Données de démonstration déjà présentes.")
        else:
            seed_demo(db)
            print("Données créées. Connexion : demo@restovision.tn / demo1234")
