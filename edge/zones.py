"""Géométrie et lissage des comptages (sans dépendance externe, testable sans caméra)."""
from collections import deque
from statistics import median_low


def point_in_polygon(x: float, y: float, poly: list) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def foot_point(box: list) -> tuple:
    """Point au sol d'une personne : milieu du bas de la boîte (x1, y1, x2, y2)."""
    x1, y1, x2, y2 = box
    return (x1 + x2) / 2, y2


def count_per_zone(boxes: list, zones: list) -> dict:
    """Compte les personnes par zone ; chaque personne n'est comptée que dans la première zone qui la contient."""
    counts = {z["name"]: 0 for z in zones}
    for b in boxes:
        fx, fy = foot_point(b)
        for z in zones:
            if point_in_polygon(fx, fy, z["polygon"]):
                counts[z["name"]] += 1
                break
    return counts


class Smoother:
    """Médiane glissante : évite les clignotements d'une détection à l'autre."""

    def __init__(self, size: int = 3):
        self.size = size
        self.hist: dict = {}

    def push(self, key: str, value: int) -> int:
        h = self.hist.setdefault(key, deque(maxlen=self.size))
        h.append(value)
        return median_low(sorted(h))


class ChangeFilter:
    """N'envoie une valeur que si elle change, ou périodiquement (battement de cœur)."""

    def __init__(self, heartbeat_seconds: float = 60):
        self.heartbeat = heartbeat_seconds
        self.last: dict = {}

    def should_send(self, key: str, value: int, now: float) -> bool:
        prev = self.last.get(key)
        if prev is None or prev[0] != value or now - prev[1] >= self.heartbeat:
            self.last[key] = (value, now)
            return True
        return False
