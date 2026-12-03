from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
Role = Literal["manager", "waiter", "cook", "cashier"]


class RegisterIn(BaseModel):
    restaurant_name: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(pattern=EMAIL)
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: str
    password: str


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(pattern=EMAIL)
    password: str = Field(min_length=8, max_length=128)
    role: Role = "waiter"


class TableIn(BaseModel):
    number: int = Field(ge=1)
    capacity: int = Field(default=2, ge=1, le=50)
    zone: str = Field(default="salle", max_length=40)


class TableStatusIn(BaseModel):
    status: Literal["libre", "occupee", "a_nettoyer", "reservee"]


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class RecipeLineIn(BaseModel):
    ingredient_id: int
    quantity: float = Field(gt=0)


class DishIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    price: int = Field(ge=0, description="millimes")
    category_id: int | None = None
    available: bool = True
    recipe: list[RecipeLineIn] = []


class DishPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    price: int | None = Field(default=None, ge=0)
    category_id: int | None = None
    available: bool | None = None
    recipe: list[RecipeLineIn] | None = None


class IngredientIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    unit: str = Field(default="kg", max_length=20)
    stock: float = Field(default=0, ge=0)
    alert_threshold: float = Field(default=0, ge=0)
    unit_cost: float = Field(default=0, ge=0, description="millimes par unité")


class IngredientPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    unit: str | None = Field(default=None, max_length=20)
    alert_threshold: float | None = Field(default=None, ge=0)
    unit_cost: float | None = Field(default=None, ge=0)


class AdjustIn(BaseModel):
    quantity: float = Field(description="signé : négatif pour une perte")
    type: Literal["perte", "ajustement"] = "ajustement"


class PurchaseIn(BaseModel):
    quantity: float = Field(gt=0)
    total_cost: int = Field(ge=0, description="millimes")
    supplier_id: int | None = None


class SupplierIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    contact: str = Field(default="", max_length=200)


class OrderItemIn(BaseModel):
    dish_id: int
    quantity: int = Field(ge=1, le=50)
    note: str = Field(default="", max_length=200)


class OrderIn(BaseModel):
    table_id: int
    items: list[OrderItemIn] = Field(min_length=1)


class StatusIn(BaseModel):
    status: Literal["preparation", "prete", "servie", "annulee"]


class PayIn(BaseModel):
    method: Literal["cash", "card", "other"] = "cash"
    customer_id: int | None = None
    redeem_points: int = Field(default=0, ge=0)


class AssistantIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    lang: Literal["fr", "ar"] = "fr"


class CustomerIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=6, max_length=30)
    consent: bool = Field(description="Consentement du client (obligatoire)")


class ReservationIn(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=6, max_length=30)
    party_size: int = Field(ge=1, le=50)
    starts_at: datetime
    duration_min: int = Field(default=90, ge=15, le=480)
    table_id: int | None = None
    notes: str = Field(default="", max_length=200)


class PublicReservationIn(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=6, max_length=30)
    party_size: int = Field(ge=1, le=50)
    starts_at: datetime
    duration_min: int = Field(default=90, ge=15, le=480)


class ReservationStatusIn(BaseModel):
    status: Literal["arrivee", "annulee", "no_show", "terminee"]


class DeviceIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class ReadingIn(BaseModel):
    table_id: int | None = None
    zone: str = Field(default="", max_length=40)
    people: int = Field(ge=0, le=200)


class ReadingsIn(BaseModel):
    readings: list[ReadingIn] = Field(min_length=1, max_length=100)


class OrganizationIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class BranchIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    copy_menu: bool = True
