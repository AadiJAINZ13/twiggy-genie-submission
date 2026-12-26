"""Authenticated hybrid discovery over hard-filtered catalogue candidates."""
from fastapi import APIRouter
from pydantic import ConfigDict, Field, field_validator
from sqlalchemy import select

from twiggy_auth.app import app, User
from twiggy_catalog.models import Dish, Restaurant
from twiggy_mcp.policy import menu_params
from twiggy_search.api import Database, Filters, Allergen, matches
from twiggy_explain.evidence import attach
from .rank import hybrid_rank, query_tokens

router=APIRouter(tags=["Hybrid food discovery"])


class SemanticRequest(Filters):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False,str_strip_whitespace=True)
    phrase: str=Field(min_length=1,max_length=80)
    limit: int=Field(10,ge=1,le=20)
    exclude: list[Allergen]=Field(default_factory=list,max_length=7)

    @field_validator("phrase")
    @classmethod
    def validate_phrase(cls,value):
        query_tokens(value)
        return value


@router.post("/me/discover")
def discover(body:SemanticRequest,user:User,db:Database):
    profile=user["profile"]
    params=menu_params(body.model_dump(exclude={"phrase","limit"},exclude_none=True),profile)
    query=select(Dish,Restaurant).join(Restaurant).where(
        Restaurant.city==profile.city,Restaurant.is_open.is_(True))
    effective=Filters(**params)
    rows=matches(db,query,effective)
    cuisine=dict(db.execute(select(Restaurant.id,Restaurant.cuisine).where(
        Restaurant.city==profile.city,Restaurant.is_open.is_(True))).all())
    for row in rows:
        row["cuisine"]=cuisine[row["restaurant_id"]]
    result=hybrid_rank(rows,body.phrase,body.limit)
    attach(result["items"],effective,profile.city,"Local TF-IDF and exact-name bonus")
    return {**result,"mode":"local hybrid TF-IDF and curated concepts",
            "notice":"Related categories are inferred; verify menu tags and portions. Not a neural embedding search."}


app.include_router(router)
