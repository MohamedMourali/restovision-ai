"""Occupation par caméra : l'agent edge n'envoie que des comptages (jamais d'images)."""
import hashlib
import random
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import current_user, require_roles
from ..models import DiningTable, OccupancyReading, Order, User, VisionDevice, utcnow
from ..schemas import DeviceIn, ReadingsIn
from ..services import ACTIVE, local_now
from ..ws import manager

router = APIRouter(prefix="/api/vision", tags=["vision"])
RETENTION_DAYS = 14


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def device_auth(x_device_key: str = Header(...), db: Session = Depends(get_db)) -> VisionDevice:
    dev = db.scalar(select(VisionDevice).where(VisionDevice.key_hash == _hash(x_device_key)))
    if not dev:
        raise HTTPException(401, "Clé d’appareil invalide")
    return dev


@router.post("/devices", status_code=201)
def create_device(data: DeviceIn, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    key = "rvk_" + secrets.token_urlsafe(24)
    d = VisionDevice(restaurant_id=user.restaurant_id, name=data.name, key_hash=_hash(key))
    db.add(d)
    db.commit()
    return {"id": d.id, "name": d.name, "api_key": key, "note": "Cette clé n’est affichée qu’une seule fois."}


@router.get("/devices")
def list_devices(user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    now = utcnow()
    return [{"id": d.id, "name": d.name, "last_seen": d.last_seen.isoformat() if d.last_seen else None,
             "online": bool(d.last_seen and now - d.last_seen < timedelta(minutes=2))}
            for d in db.scalars(select(VisionDevice).where(VisionDevice.restaurant_id == user.restaurant_id))]


@router.delete("/devices/{did}", status_code=204)
def delete_device(did: int, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    d = db.get(VisionDevice, did)
    if not d or d.restaurant_id != user.restaurant_id:
        raise HTTPException(404, "Appareil introuvable")
    db.delete(d)
    db.commit()


def _apply_table_logic(db: Session, table: DiningTable, people: int, now) -> bool:
    """Retourne True si le statut de la table a changé."""
    if people > 0 and table.status == "libre":
        table.status = "occupee"
        return True
    if people == 0 and table.status == "occupee":
        if db.scalar(select(func.count()).select_from(Order).where(Order.table_id == table.id, Order.status.in_(ACTIVE))):
            return False
        last_pos = db.scalar(select(func.max(OccupancyReading.created_at)).where(
            OccupancyReading.table_id == table.id, OccupancyReading.people > 0,
            OccupancyReading.created_at > now - timedelta(hours=3)))
        if last_pos and (now - last_pos).total_seconds() >= settings.vision_clear_seconds:
            table.status = "a_nettoyer"
            return True
    return False


@router.post("/readings", status_code=202)
def ingest(data: ReadingsIn, dev: VisionDevice = Depends(device_auth), db: Session = Depends(get_db)):
    now = utcnow()
    rid = dev.restaurant_id
    changed = []
    for r in data.readings:
        table = None
        if r.table_id is not None:
            table = db.get(DiningTable, r.table_id)
            if not table or table.restaurant_id != rid:
                raise HTTPException(422, f"Table inconnue : {r.table_id}")
        db.add(OccupancyReading(restaurant_id=rid, table_id=r.table_id, zone=r.zone, people=r.people, created_at=now))
        db.flush()
        if table and _apply_table_logic(db, table, r.people, now):
            changed.append(table.id)
    dev.last_seen = now
    if random.random() < 0.02:  # purge occasionnelle
        db.execute(delete(OccupancyReading).where(OccupancyReading.created_at < now - timedelta(days=RETENTION_DAYS)))
    db.commit()
    for tid in changed:
        manager.publish(rid, "table.updated", {"id": tid})
    manager.publish(rid, "occupancy.updated", {})
    return {"accepted": len(data.readings), "tables_changed": changed}


@router.get("/occupancy")
def occupancy(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rid = user.restaurant_id
    now = utcnow()
    off = timedelta(minutes=settings.utc_offset_minutes)
    tables = db.scalars(select(DiningTable).where(DiningTable.restaurant_id == rid).order_by(DiningTable.number)).all()
    live = []
    for t in tables:
        last = db.scalar(select(OccupancyReading).where(OccupancyReading.table_id == t.id)
                         .order_by(OccupancyReading.id.desc()).limit(1))
        fresh = bool(last and now - last.created_at < timedelta(minutes=3))
        live.append({"table_id": t.id, "number": t.number, "status": t.status,
                     "people": last.people if fresh else None, "seen_at": last.created_at.isoformat() if last else None})
    since = now - timedelta(days=7)
    rows = db.scalars(select(OccupancyReading).where(OccupancyReading.restaurant_id == rid,
                                                     OccupancyReading.created_at >= since)).all()
    hours: dict[int, list[int]] = {}
    per_table: dict[int, list[int]] = {}
    for r in rows:
        hours.setdefault((r.created_at + off).hour, []).append(r.people)
        if r.table_id:
            per_table.setdefault(r.table_id, []).append(r.people)
    nums = {t.id: t.number for t in tables}
    devices = db.scalars(select(VisionDevice).where(VisionDevice.restaurant_id == rid)).all()
    return {
        "tables": live,
        "people_now": sum(x["people"] or 0 for x in live),
        "devices_online": sum(1 for d in devices if d.last_seen and now - d.last_seen < timedelta(minutes=2)),
        "devices_total": len(devices),
        "avg_people_by_hour": [round(sum(hours[h]) / len(hours[h]), 2) if h in hours else 0 for h in range(24)],
        "busiest_tables": sorted(({"table_id": k, "number": nums.get(k), "avg_people": round(sum(v) / len(v), 2)}
                                  for k, v in per_table.items()), key=lambda x: -x["avg_people"])[:5],
    }
