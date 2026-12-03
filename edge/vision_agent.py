#!/usr/bin/env python3
"""Agent caméra RestoVision : lit un flux vidéo, compte les personnes par zone (table) et envoie
UNIQUEMENT des comptages à l'API. Aucune image n'est stockée ni transmise.

Exemples :
  python vision_agent.py --config config.json --snapshot frame.jpg   # une image pour dessiner les zones
  python vision_agent.py --config config.json --preview preview.jpg  # zones + détections dessinées
  python vision_agent.py --config config.json                        # exécution normale
  python vision_agent.py --config config.json --simulate             # test sans caméra ni modèle
"""
import argparse
import json
import random
import sys
import time
import urllib.error
import urllib.request

from zones import ChangeFilter, Smoother, count_per_zone


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg.setdefault("interval_seconds", 5)
    cfg.setdefault("heartbeat_seconds", 60)
    cfg.setdefault("model", "yolov8n.pt")
    cfg.setdefault("confidence", 0.4)
    cfg.setdefault("source", 0)
    return cfg


def post_readings(cfg: dict, readings: list) -> dict:
    req = urllib.request.Request(
        cfg["api_url"].rstrip("/") + "/api/vision/readings",
        data=json.dumps({"readings": readings}).encode(),
        headers={"Content-Type": "application/json", "X-Device-Key": cfg["device_key"]}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)


def grab_frame(source):
    import cv2  # import tardif : inutile en mode --simulate
    src = int(source) if str(source).isdigit() else source
    cap = cv2.VideoCapture(src)
    try:
        for _ in range(5):  # vide le tampon pour éviter une image périmée (RTSP)
            cap.grab()
        ok, frame = cap.read()
    finally:
        cap.release()
    if not ok:
        raise RuntimeError(f"Impossible de lire la source vidéo : {source}")
    return frame


class YoloDetector:
    def __init__(self, model: str, confidence: float):
        from ultralytics import YOLO  # pip install ultralytics
        self.model = YOLO(model)
        self.confidence = confidence

    def person_boxes(self, frame) -> list:
        res = self.model.predict(frame, classes=[0], conf=self.confidence, verbose=False)
        return res[0].boxes.xyxy.tolist()


def draw_preview(frame, zones: list, boxes: list, counts: dict):
    import cv2
    import numpy as np
    out = frame.copy()
    for z in zones:
        pts = np.array(z["polygon"], dtype="int32")
        cv2.polylines(out, [pts], True, (0, 200, 0), 2)
        label = f'{z["name"]}: {counts.get(z["name"], 0)}'
        cv2.putText(out, label, tuple(int(v) for v in pts[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 0), 2)
    for x1, y1, x2, y2 in boxes:
        cv2.rectangle(out, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 255), 2)
        cv2.circle(out, (int((x1 + x2) / 2), int(y2)), 4, (255, 0, 0), -1)
    return out


def build_readings(cfg: dict, counts: dict, smoother: Smoother, flt: ChangeFilter, now: float) -> list:
    out = []
    for z in cfg["zones"]:
        n = smoother.push(z["name"], counts.get(z["name"], 0))
        if flt.should_send(z["name"], n, now):
            out.append({"table_id": z.get("table_id"), "zone": z["name"], "people": n})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--simulate", action="store_true", help="envoie des comptages aléatoires (test du pipeline)")
    ap.add_argument("--snapshot", metavar="FICHIER", help="enregistre une image de la caméra et quitte")
    ap.add_argument("--preview", metavar="FICHIER", help="enregistre une image annotée (zones + détections) et quitte")
    ap.add_argument("--once", action="store_true", help="un seul cycle puis quitte")
    args = ap.parse_args()
    cfg = load_config(args.config)

    if args.snapshot:
        import cv2
        cv2.imwrite(args.snapshot, grab_frame(cfg["source"]))
        print("Image enregistrée :", args.snapshot)
        return 0

    detector = None if args.simulate else YoloDetector(cfg["model"], cfg["confidence"])
    if args.preview:
        import cv2
        frame = grab_frame(cfg["source"])
        boxes = detector.person_boxes(frame)
        cv2.imwrite(args.preview, draw_preview(frame, cfg["zones"], boxes, count_per_zone(boxes, cfg["zones"])))
        print("Aperçu enregistré :", args.preview)
        return 0

    smoother, flt = Smoother(3), ChangeFilter(cfg["heartbeat_seconds"])
    backoff = 1
    while True:
        try:
            if args.simulate:
                counts = {z["name"]: random.choice([0, 0, 1, 2, 3, 4]) for z in cfg["zones"]}
            else:
                counts = count_per_zone(detector.person_boxes(grab_frame(cfg["source"])), cfg["zones"])
            readings = build_readings(cfg, counts, smoother, flt, time.time())
            if readings:
                print(time.strftime("%H:%M:%S"), "envoi :", post_readings(cfg, readings))
            backoff = 1
        except (urllib.error.URLError, RuntimeError, OSError) as e:
            print("Erreur :", e, f"- nouvel essai dans {backoff}s", file=sys.stderr)
            time.sleep(backoff)
            backoff = min(backoff * 2, 60)
            continue
        if args.once:
            return 0
        time.sleep(cfg["interval_seconds"])


if __name__ == "__main__":
    sys.exit(main())
