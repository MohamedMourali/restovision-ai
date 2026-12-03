"""Les migrations Alembic doivent produire exactement le schéma des modèles."""
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def alembic(args, db):
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db}"}
    return subprocess.run([sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=env, capture_output=True, text=True)


def test_upgrade_matches_models_and_downgrade_works(tmp_path):
    db = tmp_path / "m.db"
    r = alembic(["upgrade", "head"], db)
    assert r.returncode == 0, r.stderr
    r = alembic(["check"], db)
    assert r.returncode == 0, r.stdout + r.stderr  # aucune différence modèle / migrations
    r = alembic(["downgrade", "base"], db)
    assert r.returncode == 0, r.stderr


def test_seed_runs_on_migrated_database(tmp_path):
    db = tmp_path / "s.db"
    assert alembic(["upgrade", "head"], db).returncode == 0
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db}", "AUTO_CREATE_TABLES": "0"}
    r = subprocess.run([sys.executable, "-m", "app.seed"], cwd=BACKEND, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "demo@restovision.tn" in r.stdout, r.stderr
