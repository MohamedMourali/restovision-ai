import hashlib
import hmac
import os
import time

import jwt

from .config import settings

ALGO = "HS256"
ADMIN_ROLES = ("manager", "owner")


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return f"pbkdf2${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, dk = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000)
        return hmac.compare_digest(calc.hex(), dk)
    except ValueError:
        return False


def create_token(user, rid: int | None = None) -> str:
    payload = {
        "sub": str(user.id),
        "rid": rid if rid is not None else user.restaurant_id,
        "role": user.role,
        "exp": int(time.time()) + settings.token_minutes * 60,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGO)


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.secret_key, algorithms=[ALGO])
