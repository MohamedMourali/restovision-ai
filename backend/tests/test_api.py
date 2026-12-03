from conftest import register


def make_staff(client, manager, role, email):
    r = client.post("/api/users", json={"name": role.title() + " X", "email": email,
                                        "password": "motdepasse1", "role": role}, headers=manager)
    assert r.status_code == 201, r.text
    login = client.post("/api/auth/login", json={"email": email, "password": "motdepasse1"})
    return {"Authorization": "Bearer " + login.json()["access_token"]}


def order(client, headers, setup, qty=2):
    return client.post("/api/orders", json={"table_id": setup["table"]["id"],
                                            "items": [{"dish_id": setup["dish"]["id"], "quantity": qty}]},
                       headers=headers)


def test_auth_flow(client):
    h = register(client)
    assert client.get("/api/auth/me", headers=h).json()["role"] == "manager"
    assert client.post("/api/auth/login", json={"email": "chef@test.tn", "password": "faux"}).status_code == 401
    dup = client.post("/api/auth/register", json={"restaurant_name": "X Y", "name": "Zed",
                                                  "email": "CHEF@test.tn", "password": "motdepasse1"})
    assert dup.status_code == 409
    assert client.get("/api/tables").status_code == 401


def test_dish_cost_and_margin(client, setup, manager):
    d = client.get("/api/dishes", headers=manager).json()[0]
    assert d["cost"] == 10000  # 0,5 kg × 20 000 millimes
    assert d["margin_pct"] == 44.4


def test_order_deducts_stock_and_blocks_when_insufficient(client, setup, manager):
    assert order(client, manager, setup, qty=2).status_code == 201
    ing = client.get("/api/ingredients", headers=manager).json()[0]
    assert ing["stock"] == 9.0
    r = order(client, manager, setup, qty=40)  # 20 kg demandés, 9 disponibles
    assert r.status_code == 409 and "Poisson" in r.json()["detail"]
    assert client.get("/api/ingredients", headers=manager).json()[0]["stock"] == 9.0


def test_full_order_lifecycle_and_roles(client, setup, manager):
    waiter = make_staff(client, manager, "waiter", "w@test.tn")
    cook = make_staff(client, manager, "cook", "c@test.tn")
    cashier = make_staff(client, manager, "cashier", "k@test.tn")
    o = order(client, waiter, setup).json()
    oid = o["id"]
    assert o["total"] == 36000
    assert client.get("/api/tables", headers=waiter).json()[0]["status"] == "occupee"
    st = lambda h, s: client.patch(f"/api/orders/{oid}/status", json={"status": s}, headers=h)
    assert st(waiter, "preparation").status_code == 403  # réservé à la cuisine
    assert st(cook, "preparation").status_code == 200
    assert st(cook, "servie").status_code == 409  # transition invalide
    assert st(cook, "prete").status_code == 200
    assert st(waiter, "servie").status_code == 200
    pay = lambda h: client.post(f"/api/orders/{oid}/pay", json={"method": "cash"}, headers=h)
    assert pay(waiter).status_code == 403
    assert pay(cashier).json()["status"] == "payee"
    assert pay(cashier).status_code == 409
    assert client.get("/api/tables", headers=waiter).json()[0]["status"] == "a_nettoyer"
    dash = client.get("/api/dashboard", headers=cashier).json()
    assert dash["revenue"] == 36000 and dash["cogs"] == 20000 and dash["gross_margin"] == 16000
    assert dash["top_dishes"][0]["quantity"] == 2


def test_cancel_restores_stock(client, setup, manager):
    oid = order(client, manager, setup, qty=4).json()["id"]
    assert client.get("/api/ingredients", headers=manager).json()[0]["stock"] == 8.0
    r = client.patch(f"/api/orders/{oid}/status", json={"status": "annulee"}, headers=manager)
    assert r.status_code == 200
    assert client.get("/api/ingredients", headers=manager).json()[0]["stock"] == 10.0
    assert client.get("/api/tables", headers=manager).json()[0]["status"] == "libre"


def test_purchase_updates_stock_and_weighted_cost(client, setup, manager):
    iid = setup["ing"]["id"]
    r = client.post(f"/api/ingredients/{iid}/purchase", json={"quantity": 10, "total_cost": 300000}, headers=manager)
    assert r.status_code == 201
    body = r.json()
    assert body["stock"] == 20 and body["unit_cost"] == 25000  # (10×20000 + 300000) / 20
    mv = client.get(f"/api/ingredients/{iid}/movements", headers=manager).json()
    assert mv[0]["type"] == "achat"


def test_low_stock_alert_in_dashboard(client, setup, manager):
    order(client, manager, setup, qty=17)  # 8,5 kg consommés -> 1,5 kg <= seuil 2
    low = client.get("/api/dashboard", headers=manager).json()["low_stock"]
    assert [i["name"] for i in low] == ["Poisson"]


def test_tenant_isolation(client, setup, manager):
    other = register(client, email="autre@test.tn", resto="Autre Resto")
    assert client.get("/api/tables", headers=other).json() == []
    assert client.get("/api/dishes", headers=other).json() == []
    assert client.delete(f"/api/dishes/{setup['dish']['id']}", headers=other).status_code == 404
    r = client.post("/api/orders", json={"table_id": setup["table"]["id"],
                                         "items": [{"dish_id": setup["dish"]["id"], "quantity": 1}]}, headers=other)
    assert r.status_code == 404


def test_public_qr_menu_and_order(client, setup, manager):
    rid = client.get("/api/auth/me", headers=manager).json()["restaurant_id"]
    menu = client.get(f"/api/public/{rid}/menu").json()
    assert menu["dishes"][0]["in_stock"] is True and "cost" not in menu["dishes"][0]
    tid = setup["table"]["id"]
    r = client.post(f"/api/public/{rid}/tables/{tid}/orders",
                    json={"table_id": tid, "items": [{"dish_id": setup["dish"]["id"], "quantity": 1}]})
    assert r.status_code == 201 and r.json()["total"] == 18000
    assert client.get(f"/api/tables/{tid}/qr", headers=manager).headers["content-type"] == "image/svg+xml"


def test_assistant_rules_fallback(client, setup, manager):
    a = client.post("/api/assistant", json={"question": "Quel plat a la meilleure marge ?"}, headers=manager).json()
    assert a["source"] == "rules" and "Couscous" in a["answer"]


def test_websocket_receives_order_event(client, setup, manager):
    token = manager["Authorization"].split()[1]
    with client.websocket_connect(f"/ws?token={token}") as ws:
        order(client, manager, setup, qty=1)
        assert ws.receive_json()["event"] == "order.created"


def test_websocket_rejects_bad_token(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws?token=nope"):
            pass
