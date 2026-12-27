"""Authenticated, read-only counterfactuals; no profile/cart mutation."""
from fastapi import APIRouter
from pydantic import ConfigDict,Field
from sqlalchemy import select
from twiggy_auth.app import app,User
from twiggy_catalog.models import Dish,Restaurant
from twiggy_mcp.policy import menu_params
from twiggy_search.api import Database,Filters,Allergen,matches
from .rank import proposals, joint_frontier

router=APIRouter(tags=["Preference negotiation"])

class NegotiationRequest(Filters):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False,str_strip_whitespace=True)
    exclude:list[Allergen]=Field(default_factory=list,max_length=7)

@router.post("/me/negotiation")
def negotiate(body:NegotiationRequest,user:User,db:Database):
    profile=user["profile"]
    original=body.model_dump(exclude_none=True)
    query=select(Dish,Restaurant).join(Restaurant).where(Restaurant.city==profile.city,Restaurant.is_open.is_(True))
    def candidates(params):
        return matches(db,query,Filters(**menu_params(params,profile)))
    baseline=candidates(original)
    budget_rows=[];eta_rows=[]
    if not baseline:
        # Only an explicit request cap may be widened. Saved profile budget
        # is reapplied by menu_params even when max_total is absent.
        if body.max_total is not None and (profile.budget is None or body.max_total<profile.budget):
            budget_rows=candidates({k:v for k,v in original.items() if k!="max_total"})
        if body.max_eta is not None:
            eta_rows=candidates({k:v for k,v in original.items() if k!="max_eta"})
    joint=[]
    if (not baseline and not budget_rows and not eta_rows and body.max_total is not None
            and body.max_eta is not None and (profile.budget is None or body.max_total<profile.budget)):
        both=candidates({k:v for k,v in original.items() if k not in ("max_total","max_eta")})
        joint=joint_frontier(both,body.max_total,body.max_eta,profile.budget)
    return dict(baseline_count=len(baseline),joint=joint,
                proposals=proposals(len(baseline),body.max_total,body.max_eta,profile.budget,budget_rows,eta_rows),
                mode="read-only cap negotiation",
                notice="Hypothetical request caps only; profile, diet, tags, dish/cuisine and quantity unchanged. ETA simulated. No order or profile change.")
app.include_router(router)
