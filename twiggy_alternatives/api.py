"""Authenticated zero-result recovery. Only the literal dish name may be relaxed."""
from fastapi import APIRouter
from pydantic import ConfigDict, Field, field_validator
from sqlalchemy import select
from twiggy_auth.app import app, User
from twiggy_catalog.models import Dish, Restaurant
from twiggy_mcp.policy import menu_params
from twiggy_search.api import Database, Filters, Allergen, matches
from twiggy_guardrails.intents import normalize
from twiggy_explain.evidence import attach
from .rank import rank, tokens

router=APIRouter(tags=["Constrained alternatives"])


class AlternativeRequest(Filters):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False,str_strip_whitespace=True)
    q: str=Field(min_length=1,max_length=80)
    exclude: list[Allergen]=Field(default_factory=list,max_length=7)
    limit: int=Field(5,ge=1,le=20)

    @field_validator("q")
    @classmethod
    def valid_name(cls,value):
        normalize(value)
        if not tokens(value):
            raise ValueError("Provide a literal dish name.")
        return value


@router.post("/me/alternatives")
def alternatives(body:AlternativeRequest,user:User,db:Database):
    profile=user["profile"]
    args=menu_params(body.model_dump(exclude={"limit"},exclude_none=True),profile)
    base=select(Dish,Restaurant).join(Restaurant).where(
        Restaurant.city==profile.city,Restaurant.is_open.is_(True))
    exact=matches(db,base,Filters(**args))
    if exact:
        return {"mode":"exact_available","total":len(exact),"items":attach(exact[:body.limit],Filters(**args),profile.city,"Catalogue rating, then unit price and dish ID"),
                "requested_dish":body.q,"relaxed_fields":[]}
    # Never touch cuisine, restaurant, diet, tags, spice, quantity, cost, ETA or location.
    args["q"]=""
    rows=matches(db,base,Filters(**args))
    return {"mode":"alternatives","total":len(rows),"items":attach(rank(rows,body.q,body.limit),Filters(**args),profile.city,"Name overlap, related family, then catalogue rating; dish name broadened"),
            "requested_dish":body.q,"relaxed_fields":["q"],
            "notice":"Only the literal dish name was broadened. Food families are inferred; catalogue tags do not guarantee allergy safety."}


app.include_router(router)
