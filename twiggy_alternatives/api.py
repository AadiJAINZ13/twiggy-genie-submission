"""Authenticated zero-result recovery. Only one explicitly requested search field may be broadened."""
from typing import Literal
from fastapi import APIRouter
from pydantic import ConfigDict, Field, model_validator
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
    q: str=Field("",max_length=80)
    broaden: Literal["dish","cuisine"]="dish"
    exclude: list[Allergen]=Field(default_factory=list,max_length=7)
    limit: int=Field(5,ge=1,le=20)

    @model_validator(mode="after")
    def valid_target(self):
        value=self.q if self.broaden=="dish" else self.cuisine
        normalize(value)
        if not tokens(value) or (self.broaden=="cuisine" and self.q):
            raise ValueError("Provide a dish name, or explicitly broaden a cuisine-only search.")
        return self


@router.post("/me/alternatives")
def alternatives(body:AlternativeRequest,user:User,db:Database):
    profile=user["profile"]
    args=menu_params(body.model_dump(exclude={"limit","broaden"},exclude_none=True),profile)
    base=select(Dish,Restaurant).join(Restaurant).where(
        Restaurant.city==profile.city,Restaurant.is_open.is_(True))
    exact=matches(db,base,Filters(**args))
    if exact:
        return {"mode":"exact_available","total":len(exact),"items":attach(exact[:body.limit],Filters(**args),profile.city,"Catalogue rating, then unit price and dish ID"),
                "requested_dish":body.q,"relaxed_fields":[]}
    field="q" if body.broaden=="dish" else "cuisine"
    args[field]=""
    rows=matches(db,base,Filters(**args))
    if field=="q":
        items=rank(rows,body.q,body.limit)
        ranking="Name overlap, related family, then catalogue rating"
    else:
        items=[dict(row,alternative_kind="different cuisine",
                    alternative_reasons=["Other cuisine; not an equivalent to the requested cuisine."])
               for row in rows[:body.limit]]
        ranking="Catalogue rating, then unit price and dish ID"
    return {"mode":"alternatives","total":len(rows),"items":attach(items,Filters(**args),profile.city,ranking),
            "requested_dish":body.q,"relaxed_fields":[field],
            "notice":"Only the requested "+body.broaden+" filter was broadened. Catalogue tags do not guarantee allergy safety."}


app.include_router(router)
