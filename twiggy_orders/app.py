from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal
from twiggy_search.api import Allergen

from twiggy_auth.app import User, app
from twiggy_auth import store
from . import service as svc

router = APIRouter(tags=["Cart and simulated orders"])


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Item(Input):
    revision: int = Field(ge=0)
    dish_id: str = Field(pattern=r"^D[0-9]{4}$")
    quantity: int = Field(ge=0, le=100)


class Preview(Input):
    revision: int = Field(ge=0)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    max_total: int | None = Field(None,ge=0,le=10000000)
    max_eta: int | None = Field(None,ge=1,le=1440)
    diet: Literal["any","veg","jain","nonveg","egg"] = "any"
    exclude: list[Allergen] = Field(default_factory=list,max_length=7)
    min_spice: int = Field(0,ge=0,le=5)
    max_spice: int = Field(5,ge=0,le=5)

    @model_validator(mode="after")
    def spice_range(self):
        if self.min_spice>self.max_spice:
            raise ValueError("Invalid spice range")
        return self


class Confirmation(Input):
    quote_id: str = Field(min_length=32,max_length=32)
    confirmed: bool
    confirmation_challenge: str | None = Field(None,pattern=r"^[A-Za-z0-9_-]{32}$")


class CancelPreview(Input):
    quote_id: str = Field(min_length=32,max_length=32)


@router.get("/cart")
def get_cart(user: User):
    with svc.transaction() as db:
        uid = user["id"]
        rev, lines = svc.cart(db,uid)
        try:
            return svc.price(db,svc.profile(db,uid),rev,lines)
        except HTTPException as exc:
            return dict(revision=rev, quantities=lines, blocked=exc.detail, total_inr=None)


@router.put("/cart/items")
def set_quantity(item: Item, user: User):
    """Set absolute quantity. Zero removes a dish."""
    return svc.modify(user["id"], item.revision,item.dish_id,item.quantity)


@router.delete("/cart")
def clear_cart(user: User, revision: int = Query(ge=0)):
    return svc.modify(user["id"],revision)


@router.post("/checkout/preview")
def preview(body: Preview, user: User):
    return svc.preview(user["id"],body)


@router.post("/checkout/confirm")
def confirm(body: Confirmation,user: User):
    if not body.confirmed:
        raise HTTPException(409,"Explicit confirmation required")
    return svc.confirm(user["id"],body.quote_id,body.confirmation_challenge)


@router.post("/checkout/cancel")
def cancel(body: CancelPreview,user: User):
    return svc.cancel_preview(user["id"],body.quote_id)


@router.post("/checkout/recover")
def recover(body: CancelPreview,user: User):
    return svc.recover_checkout(user["id"],body.quote_id)


@router.get("/orders")
def recent_orders(user: User):
    """Bounded, owner-only, read-only summary; no delivery or private account data."""
    with store.connection() as db:
        rows = db.execute("SELECT * FROM orders WHERE owner=? ORDER BY created DESC,id DESC LIMIT 10",
                          (user["id"],)).fetchall()
        receipts = [svc.receipt(row) for row in rows]
    return {"orders": [{k: item[k] for k in ("order_id", "created_at_unix", "status", "total_inr")}
                       for item in receipts]}


@router.get("/orders/{order_id}")
def status(order_id: str,user: User):
    with store.connection() as db:
        order = db.execute("SELECT * FROM orders WHERE id=? AND owner=?",
                           (order_id,user["id"])).fetchone()
        if not order:
            raise HTTPException(404,"Order not found")
        return svc.receipt(order)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str,user: User):
    return svc.cancel_order(user["id"],order_id)


@app.middleware("http")
async def protect_cache(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(("/cart","/checkout","/orders")):
        response.headers["Cache-Control"] = "no-store"
    return response


# Compose with the existing authentication lifespan.
from contextlib import asynccontextmanager
previous_lifespan = app.router.lifespan_context


@asynccontextmanager
async def lifespan(application):
    async with previous_lifespan(application):
        svc.initialize()
        yield


app.router.lifespan_context = lifespan
app.include_router(router)
