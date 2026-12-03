import os
import sys
from pathlib import Path

os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ["SECRET_KEY"] = "test-secret-key-with-enough-length-0123456789"
os.environ.pop("ANTHROPIC_API_KEY", None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(engine)


def register(client, email="chef@test.tn", name="Chef", resto="Chez Test"):
    r = client.post("/api/auth/register", json={"restaurant_name": resto, "name": name,
                                                "email": email, "password": "motdepasse1"})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture()
def manager(client):
    return register(client)


@pytest.fixture()
def setup(client, manager):
    """Un restaurant avec 1 table, 1 ingrédient (10 kg) et 1 plat (0,5 kg / portion)."""
    t = client.post("/api/tables", json={"number": 1, "capacity": 4}, headers=manager).json()
    i = client.post("/api/ingredients", json={"name": "Poisson", "unit": "kg", "stock": 10,
                                              "alert_threshold": 2, "unit_cost": 20000}, headers=manager).json()
    d = client.post("/api/dishes", json={"name": "Couscous", "price": 18000,
                                         "recipe": [{"ingredient_id": i["id"], "quantity": 0.5}]},
                    headers=manager).json()
    return {"table": t, "ing": i, "dish": d}
