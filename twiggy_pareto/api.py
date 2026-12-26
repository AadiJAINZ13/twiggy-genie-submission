"""Authenticated read-only Pareto search. Hard filters precede optimization."""
from fastapi import APIRouter, HTTPException
from pydantic import ConfigDict, Field, model_validator
from sqlalchemy import select
from twiggy_auth.app import User, app
from twiggy_catalog.models import Dish, Restaurant
from twiggy_mcp.policy import menu_params
from twiggy_search.api import Database, Filters, Allergen, matches
from twiggy_explain.evidence import attach
from .rank import pareto

router=APIRouter(tags=["Pareto trade-offs"])

class ParetoRequest(Filters):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False,str_strip_whitespace=True)
    limit: int=Field(10,ge=1,le=20)
    exclude: list[Allergen]=Field(default_factory=list,max_length=7)
    @model_validator(mode="after")
    def require_eta_point(self):
        if self.lat is None or self.lng is None:
            raise ValueError("Both delivery coordinates required for simulated ETA optimization.")
        return self

@router.post("/me/pareto")
def optimize(body:ParetoRequest,user:User,db:Database):
    profile=user["profile"]
    params=menu_params(body.model_dump(exclude={"limit"},exclude_none=True),profile)
    effective=Filters(**params)
    query=select(Dish,Restaurant).join(Restaurant).where(Restaurant.city==profile.city,Restaurant.is_open.is_(True))
    rows=matches(db,query,effective)
    try:
        result=pareto(rows,body.limit)
    except ValueError as error:
        raise HTTPException(422,str(error)) from error
    attach(result["items"],effective,profile.city,"Exact Pareto frontier; minimax normalized regret and objective extremes")
    return {**result,"mode":"local Pareto trade-offs","notice":"Non-dominated among current eligible candidates; ETA simulated, rating from catalogue. Not an order or allergy guarantee."}

app.include_router(router)
