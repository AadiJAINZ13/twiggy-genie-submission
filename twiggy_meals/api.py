"""Authenticated, bounded meal planning and atomic cart selection."""
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field, model_validator
from sqlalchemy import select

from twiggy_auth.app import User, app
from twiggy_catalog.models import Dish, Restaurant
from twiggy_orders.app import Input
from twiggy_orders import service as svc
from twiggy_search.api import Database, Filters, Allergen, matches, travel
from twiggy_mcp.policy import menu_params
from types import SimpleNamespace
from .algorithm import best_meals, MAX_BUDGET, MAX_PEOPLE

router = APIRouter(tags=["Smart meal planner"])


class MealRequest(Input):
    people: int = Field(ge=1, le=MAX_PEOPLE)
    max_total: int = Field(ge=1, le=MAX_BUDGET)
    diet: Literal["any", "veg", "jain", "egg", "nonveg"] = "any"
    exclude: list[Allergen] = Field(default_factory=list, max_length=7)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    max_eta: int | None = Field(None, ge=1, le=1440)


DishID = Annotated[str, Field(pattern=r"^D[0-9]{4}$")]
Qty = Annotated[int, Field(ge=1, le=MAX_PEOPLE)]


class MealSelection(MealRequest):
    revision: int = Field(ge=0)
    expected_total: int = Field(ge=0, le=MAX_BUDGET)
    items: dict[DishID, Qty] = Field(min_length=1, max_length=MAX_PEOPLE)

    @model_validator(mode="after")
    def check_servings(self):
        if sum(self.items.values()) != self.people:
            raise ValueError("Quantity total must equal group size")
        return self


def effective(body: MealRequest, profile):
    # Reuse existing profile policy; never weaken saved diet/allergen/budget.
    return menu_params(body.model_dump(include={"diet", "exclude", "max_total", "lat", "lng", "max_eta"},
                                      exclude_none=True), profile)


@router.post("/cart/meal-plan")
def plan(body: MealRequest, user: User, db: Database):
    profile = user["profile"]
    params = effective(body, profile)
    query = select(Dish, Restaurant).join(Restaurant).where(
        Restaurant.city == profile.city, Restaurant.is_open.is_(True))
    rows = matches(db, query, Filters(**params))
    plans = best_meals(rows, body.people, params["max_total"])
    return {"plans": plans, "effective_budget": params["max_total"],
            "simulated": True, "notice": "One catalogue serving per guest. Tags do not guarantee allergy safety."}


@router.post("/cart/meal-selection")
def select_meal(body: MealSelection, user: User):
    uid = user["id"]
    with svc.transaction() as db:
        rev, current = svc.cart(db, uid)
        if rev != body.revision or current:
            raise HTTPException(409, "Cart changed or not empty. Clear explicitly before selecting a meal.")
        profile = svc.profile(db, uid)
        params = effective(body, profile)
        view = svc.price(db, profile, rev + 1, body.items)
        if view["total_inr"] != body.expected_total or view["total_inr"] > params["max_total"]:
            raise HTTPException(409, "Meal price or budget changed. Plan again.")
        for line in view["items"]:
            if set(line["allergens"]).intersection(params["exclude"]):
                raise HTTPException(409, "Excluded allergen in meal")
            dish = db.execute("SELECT veg_type,jain_friendly FROM catalog.dishes WHERE id=?",
                              (line["dish_id"],)).fetchone()
            diet = params["diet"]
            if ((diet in ("veg", "jain") and dish["veg_type"] != "veg") or
                (diet == "jain" and not dish["jain_friendly"]) or
                (diet in ("egg", "nonveg") and dish["veg_type"] != diet)):
                raise HTTPException(409, "Requested dietary restriction")
        r = db.execute("SELECT lat,lng FROM catalog.restaurants WHERE id=?",
                       (view["restaurant_id"],)).fetchone()
        eta = travel(SimpleNamespace(**dict(r)), body) + max(i["prep_minutes"] for i in view["items"])
        if body.max_eta is not None and eta > body.max_eta:
            raise HTTPException(409, "Meal ETA exceeds requested limit")
        svc.save(db, uid, rev + 1, body.items)
        return view


app.include_router(router)
