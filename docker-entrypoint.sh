#!/bin/sh
set -e
# Applique les migrations puis démarre l'API (derrière un proxy HTTPS en production).
alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
