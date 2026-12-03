from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user, require_roles
from ..models import Restaurant, User
from ..schemas import LoginIn, RegisterIn, UserCreate
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api", tags=["auth"])


def _user(u: User) -> dict:
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role, "restaurant_id": u.restaurant_id}


def _session(u: User) -> dict:
    return {"access_token": create_token(u), "token_type": "bearer", "user": _user(u)}


@router.post("/auth/register", status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Cet e-mail est déjà utilisé")
    resto = Restaurant(name=data.restaurant_name)
    db.add(resto)
    db.flush()
    user = User(restaurant_id=resto.id, name=data.name, email=email,
                password_hash=hash_password(data.password), role="manager")
    db.add(user)
    db.commit()
    return _session(user)


@router.post("/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "E-mail ou mot de passe incorrect")
    return _session(user)


@router.get("/auth/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {**_user(user), "restaurant_name": db.get(Restaurant, user.restaurant_id).name}


@router.get("/users")
def list_users(user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    return [_user(u) for u in db.scalars(select(User).where(User.restaurant_id == user.restaurant_id))]


@router.post("/users", status_code=201)
def create_user(data: UserCreate, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Cet e-mail est déjà utilisé")
    u = User(restaurant_id=user.restaurant_id, name=data.name, email=email,
             password_hash=hash_password(data.password), role=data.role)
    db.add(u)
    db.commit()
    return _user(u)
