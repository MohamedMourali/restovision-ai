from datetime import timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.models import OccupancyReading, Order, StockMovement, utcnow
from app.services import local_now
from conftest import register


def slot(days=1, hour=20):
    return (local_now() + timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0).isoformat()


def add_tables(client, h):
    return [client.post("/api/tables", json={"number": n, "capacity": c}, headers=h).json() for n, c in ((1, 2), (2, 4))]


def served_order(client, h, setup, qty=2):
    oid = client.post("/api/orders", json={"table_id": setup["table"]["id"],
                                           "items": [{"dish_id": setup["dish"]["id"], "quantity": qty}]}, headers=h).json()["id"]
    for s in ("preparation", "prete", "servie"):
        assert client.patch(f"/api/orders/{oid}/status", json={"status": s}, headers=h).status_code == 200
    return oid


# ---------------- réservations ----------------
def test_reservations_auto_table_conflicts_and_arrival(client, manager):
    t1, t2 = add_tables(client, manager)
    body = {"customer_name": "Ali Ben Salah", "phone": "20123456", "party_size": 2, "starts_at": slot()}
    r1 = client.post("/api/reservations", json=body, headers=manager)
    assert r1.status_code == 201 and r1.json()["table_number"] == 1  # plus petite table suffisante
    r2 = client.post("/api/reservations", json=body, headers=manager)
    assert r2.status_code == 201 and r2.json()["table_number"] == 2  # table 1 prise -> table 2
    assert client.post("/api/reservations", json=body, headers=manager).status_code == 409  # plus rien
    big = client.post("/api/reservations", json={**body, "party_size": 8}, headers=manager)
    assert big.status_code == 409
    past = client.post("/api/reservations", json={**body, "starts_at": slot(-2)}, headers=manager)
    assert past.status_code == 422
    av = client.get("/api/reservations/availability", params={"party_size": 2, "starts_at": slot(), "duration_min": 90}, headers=manager)
    assert av.json() == []
    # créneau décalé de 2 h : tout est libre
    av2 = client.get("/api/reservations/availability", params={"party_size": 2, "starts_at": slot(hour=22)}, headers=manager)
    assert len(av2.json()) == 2
    rid = r1.json()["id"]
    arr = client.patch(f"/api/reservations/{rid}/status", json={"status": "arrivee"}, headers=manager)
    assert arr.status_code == 200
    tables = {t["number"]: t["status"] for t in client.get("/api/tables", headers=manager).json()}
    assert tables[1] == "occupee"
    assert client.patch(f"/api/reservations/{r2.json()['id']}/status", json={"status": "annulee"}, headers=manager).status_code == 200
    assert len(client.get("/api/reservations", headers=manager, params={"date": slot()[:10]}).json()) == 2
    assert client.post("/api/reservations", json=body, headers=manager).status_code == 201  # table 2 libérée


def test_public_reservation(client, manager):
    add_tables(client, manager)
    rid = client.get("/api/auth/me", headers=manager).json()["restaurant_id"]
    r = client.post(f"/api/public/{rid}/reservations", json={"customer_name": "Sami T", "phone": "55123456",
                                                            "party_size": 3, "starts_at": slot()})
    assert r.status_code == 201 and r.json()["status"] == "confirmee"
    assert client.post("/api/public/999/reservations", json={"customer_name": "X Y", "phone": "55123456",
                                                            "party_size": 2, "starts_at": slot()}).status_code == 404


# ---------------- fidélité ----------------
def test_loyalty_earn_redeem_and_erasure(client, setup, manager):
    no_consent = client.post("/api/customers", json={"name": "Nour A", "phone": "22111222", "consent": False}, headers=manager)
    assert no_consent.status_code == 422
    c = client.post("/api/customers", json={"name": "Nour A", "phone": "22111222", "consent": True}, headers=manager).json()
    assert client.post("/api/customers", json={"name": "Autre", "phone": "22111222", "consent": True}, headers=manager).status_code == 409
    o1 = served_order(client, manager, setup, qty=2)  # 36 000 millimes -> 36 points
    p = client.post(f"/api/orders/{o1}/pay", json={"method": "cash", "customer_id": c["id"]}, headers=manager).json()
    assert p["net"] == 36000 and p["discount"] == 0
    assert client.get(f"/api/customers/{c['id']}", headers=manager).json()["points"] == 36
    o2 = served_order(client, manager, setup, qty=2)
    assert client.post(f"/api/orders/{o2}/pay", json={"method": "cash", "customer_id": c["id"], "redeem_points": 99},
                       headers=manager).status_code == 409  # points insuffisants
    assert client.post(f"/api/orders/{o2}/pay", json={"method": "cash", "redeem_points": 5}, headers=manager).status_code == 422
    p2 = client.post(f"/api/orders/{o2}/pay", json={"method": "cash", "customer_id": c["id"], "redeem_points": 30},
                     headers=manager).json()
    assert p2["discount"] == 1500 and p2["net"] == 34500  # 30 points × 50 millimes
    cust = client.get(f"/api/customers/{c['id']}", headers=manager).json()
    assert cust["points"] == 36 - 30 + 34 and cust["visits"] == 2
    assert [t["reason"] for t in cust["transactions"]] == ["utilisation", "gain", "gain"]
    dash = client.get("/api/dashboard", headers=manager).json()
    assert dash["revenue"] == 36000 + 34500
    assert client.get("/api/customers", params={"q": "2211"}, headers=manager).json()[0]["name"] == "Nour A"
    assert client.delete(f"/api/customers/{c['id']}", headers=manager).status_code == 204
    assert client.get(f"/api/customers/{c['id']}", headers=manager).status_code == 404
    assert client.get(f"/api/orders/{o1}", headers=manager).json()["customer_id"] is None


# ---------------- prévisions ----------------
def test_forecast_uses_history(client, setup, manager):
    served_order(client, manager, setup, qty=2)
    with SessionLocal() as db:  # antidate la commande et ses mouvements de stock de 6 jours
        past = utcnow() - timedelta(days=6)
        for o in db.scalars(select(Order)):
            o.created_at = past
        for m in db.scalars(select(StockMovement).where(StockMovement.type == "consommation")):
            m.created_at = past
        db.commit()
    f = client.get("/api/forecast", headers=manager).json()
    assert f["expected_orders"] == 1.0
    assert f["dishes"][0] == {"name": "Couscous", "expected_qty": 2.0}
    ing = f["ingredients"][0]
    assert ing["name"] == "Poisson" and abs(ing["avg_daily"] - 1 / 7) < 0.01 and ing["tomorrow_need"] == 1.0
    assert ing["days_left"] > 50 and ing["suggested_purchase"] == 0
    assert f["confidence"] == "faible"


def test_forecast_empty_history(client, manager):
    f = client.get("/api/forecast", headers=manager).json()
    assert f["history_days"] == 0 and f["expected_orders"] == 0


def test_assistant_arabic_and_forecast(client, setup, manager):
    a = client.post("/api/assistant", json={"question": "ما هو أفضل هامش ربح؟", "lang": "ar"}, headers=manager).json()
    assert "أفضل هامش" in a["answer"]
    f = client.post("/api/assistant", json={"question": "Quelles sont les prévisions de demain ?"}, headers=manager).json()
    assert "historique" in f["answer"]


# ---------------- vision ----------------
def test_vision_pipeline(client, setup, manager):
    dev = client.post("/api/vision/devices", json={"name": "Caméra salle"}, headers=manager).json()
    key = {"X-Device-Key": dev["api_key"]}
    tid = setup["table"]["id"]
    assert client.post("/api/vision/readings", json={"readings": [{"table_id": tid, "people": 2}]},
                       headers={"X-Device-Key": "faux"}).status_code == 401
    assert client.post("/api/vision/readings", json={"readings": [{"table_id": 999, "people": 1}]}, headers=key).status_code == 422
    r = client.post("/api/vision/readings", json={"readings": [{"table_id": tid, "people": 2}]}, headers=key)
    assert r.status_code == 202 and r.json()["tables_changed"] == [tid]
    assert client.get("/api/tables", headers=manager).json()[0]["status"] == "occupee"
    occ = client.get("/api/vision/occupancy", headers=manager).json()
    assert occ["people_now"] == 2 and occ["devices_online"] == 1
    # personne depuis plus de 2 min -> à nettoyer
    with SessionLocal() as db:
        for x in db.scalars(select(OccupancyReading)):
            x.created_at = utcnow() - timedelta(minutes=5)
        db.commit()
    client.post("/api/vision/readings", json={"readings": [{"table_id": tid, "people": 0}]}, headers=key)
    assert client.get("/api/tables", headers=manager).json()[0]["status"] == "a_nettoyer"
    # une commande en cours empêche le passage automatique
    client.patch(f"/api/tables/{tid}/status", json={"status": "libre"}, headers=manager)
    client.post("/api/vision/readings", json={"readings": [{"table_id": tid, "people": 3}]}, headers=key)
    client.post("/api/orders", json={"table_id": tid, "items": [{"dish_id": setup["dish"]["id"], "quantity": 1}]}, headers=manager)
    with SessionLocal() as db:
        for x in db.scalars(select(OccupancyReading)):
            x.created_at = utcnow() - timedelta(minutes=5)
        db.commit()
    client.post("/api/vision/readings", json={"readings": [{"table_id": tid, "people": 0}]}, headers=key)
    assert client.get("/api/tables", headers=manager).json()[0]["status"] == "occupee"
    assert client.get("/api/vision/devices", headers=manager).json()[0]["online"] is True
    assert client.delete(f"/api/vision/devices/{dev['id']}", headers=manager).status_code == 204


def test_vision_device_only_for_its_restaurant(client, setup, manager):
    other = register(client, email="o@test.tn", resto="Autre Lieu")
    k_other = client.post("/api/vision/devices", json={"name": "cam"}, headers=other).json()["api_key"]
    r = client.post("/api/vision/readings", json={"readings": [{"table_id": setup["table"]["id"], "people": 1}]},
                    headers={"X-Device-Key": k_other})
    assert r.status_code == 422


# ---------------- multi-sites ----------------
def test_multi_branch_flow(client, setup, manager):
    org = client.post("/api/organization", json={"name": "Groupe Test"}, headers=manager)
    assert org.status_code == 201 and org.json()["user"]["role"] == "owner"
    owner = {"Authorization": "Bearer " + org.json()["access_token"]}
    assert client.post("/api/organization", json={"name": "Encore"}, headers=owner).status_code == 403
    b = client.post("/api/organization/branches", json={"name": "Site Sfax", "copy_menu": True}, headers=owner)
    assert b.status_code == 201
    bid = b.json()["id"]
    info = client.get("/api/organization", headers=owner).json()
    assert [x["name"] for x in info["branches"]] == ["Chez Test", "Site Sfax"] and info["is_owner"]
    sw = client.post(f"/api/organization/switch/{bid}", headers=owner)
    assert sw.status_code == 200
    at_branch = {"Authorization": "Bearer " + sw.json()["access_token"]}
    assert client.get("/api/auth/me", headers=at_branch).json()["restaurant_id"] == bid
    assert client.get("/api/tables", headers=at_branch).json() == []  # tables non copiées
    dishes = client.get("/api/dishes", headers=at_branch).json()
    assert [d["name"] for d in dishes] == ["Couscous"] and dishes[0]["cost"] == 10000  # menu + recettes copiés
    assert client.get("/api/ingredients", headers=at_branch).json()[0]["stock"] == 0
    client.post("/api/tables", json={"number": 1}, headers=at_branch)
    assert len(client.get("/api/tables", headers=at_branch).json()) == 1
    assert len(client.get("/api/tables", headers=owner).json()) == 1  # site d'origine inchangé
    ov = client.get("/api/organization/overview", headers=owner).json()
    assert len(ov["branches"]) == 2
    # un autre propriétaire ne peut pas entrer
    other = register(client, email="x@test.tn", resto="Ailleurs")
    o2 = client.post("/api/organization", json={"name": "Autre groupe"}, headers=other).json()
    other_owner = {"Authorization": "Bearer " + o2["access_token"]}
    assert client.post(f"/api/organization/switch/{bid}", headers=other_owner).status_code == 403
    # le gérant simple d'un site n'a pas la vue enseigne
    staff = client.post("/api/users", json={"name": "Gérant Bis", "email": "g@test.tn", "password": "motdepasse1",
                                            "role": "manager"}, headers=at_branch)
    assert staff.status_code == 201
