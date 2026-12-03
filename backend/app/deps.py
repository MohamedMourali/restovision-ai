import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import Restaurant, User
from .security import ADMIN_ROLES, decode_token

bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not creds:
        raise HTTPException(401, "Authentification requise")
    try:
        payload = decode_token(creds.credentials)
    except jwt.PyJWTError:
        raise HTTPException(401, "Jeton invalide ou expiré")
    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(401, "Utilisateur introuvable")
    rid = payload.get("rid")
    if rid != user.restaurant_id:
        # Un propriétaire peut agir sur un autre site de la même enseigne.
        home, target = db.get(Restaurant, user.restaurant_id), db.get(Restaurant, rid)
        if (user.role != "owner" or not home or not target or home.organization_id is None
                or home.organization_id != target.organization_id):
            raise HTTPException(401, "Jeton invalide")
        db.expunge(user)  # évite de persister le changement de site
        user.restaurant_id = rid
    return user


def require_roles(*roles: str):
    """Le gérant (manager) a toujours accès."""

    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in ADMIN_ROLES and user.role not in roles:
            raise HTTPException(403, "Droits insuffisants")
        return user

    return dep
