"""Authenticated recommendations, no model calls or order writes."""
import json
from fastapi import APIRouter, HTTPException
from pydantic import ConfigDict, Field
from sqlalchemy import select

from twiggy_auth.app import User, app
from twiggy_auth import store
from twiggy_catalog.models import Dish, Restaurant
from twiggy_mcp.policy import menu_params
from twiggy_search.api import Database, Filters, Allergen, matches
from twiggy_explain.evidence import attach
from .rank import learn, recommend, Taste, MAX_HISTORY

router=APIRouter(tags=["Personalized recommendations"])


class RecommendRequest(Filters):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False,str_strip_whitespace=True)
    use_history: bool=False
    limit: int=Field(10,ge=1,le=20)
    exclude: list[Allergen]=Field(default_factory=list,max_length=7)


def user_history(uid,db):
    # The caller cannot supply an owner ID. No carts, quotes or order tokens.
    with store.connection() as conn:
        rows=conn.execute("SELECT snapshot FROM orders WHERE owner=? ORDER BY created DESC,rowid DESC LIMIT ?",
                          (uid,MAX_HISTORY)).fetchall()
    try:
        orders=[json.loads(row["snapshot"]) for row in rows]
        ids={i["dish_id"] for order in orders for i in order["items"]}
        meta={key:{"name":name,"cuisine":cuisine} for key,name,cuisine in db.execute(
            select(Dish.id,Dish.name,Restaurant.cuisine).join(Restaurant).where(Dish.id.in_(ids)))}
        return learn(orders,meta)
    except (ValueError,KeyError,TypeError) as error:
        raise HTTPException(503,"Recommendation history unavailable. Use rating-based mode.") from error


@router.post("/me/recommendations")
def recommendations(body:RecommendRequest,user:User,db:Database):
    profile=user["profile"]
    params=menu_params(body.model_dump(exclude={"limit","use_history"},exclude_none=True),profile)
    query=select(Dish,Restaurant).join(Restaurant).where(
        Restaurant.city==profile.city,Restaurant.is_open.is_(True))
    effective=Filters(**params)
    rows=matches(db,query,effective)
    cuisines=dict(db.execute(select(Restaurant.id,Restaurant.cuisine).where(
        Restaurant.city==profile.city,Restaurant.is_open.is_(True))).all())
    for row in rows:
        row["cuisine"]=cuisines[row["restaurant_id"]]
    taste=user_history(user["id"],db) if body.use_history else Taste({}, {}, None, 0)
    mode="personalized" if taste.orders else "rating_cold_start" if body.use_history else "rating_only"
    result=recommend(rows,taste,body.limit)
    attach(result["items"],effective,profile.city,"Personalized weighted score" if taste.orders else "Catalogue rating score")
    return {**result,"mode":mode,"history_orders":taste.orders,
            "notice":"Catalogue rating and simulated order preferences are ranking signals, not nutrition or allergy guarantees."}


app.include_router(router)
