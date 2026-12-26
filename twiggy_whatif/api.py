"""Authenticated read-only what-if comparisons, up to four filtered queries."""
from fastapi import APIRouter
from pydantic import ConfigDict,Field,model_validator
from sqlalchemy import select
from twiggy_auth.app import User,app
from twiggy_catalog.models import Dish,Restaurant
from twiggy_mcp.policy import menu_params
from twiggy_search.api import Database,Filters,Allergen,matches
from .scenario import Scenario,validate_scenarios,compare

router=APIRouter(tags=["What-if planning"])

class WhatIfRequest(Filters):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False,str_strip_whitespace=True)
    exclude:list[Allergen]=Field(default_factory=list,max_length=7)
    scenarios:list[Scenario]=Field(min_length=1,max_length=3)
    @model_validator(mode="after")
    def validate_comparisons(self):
        validate_scenarios(self.scenarios)
        if any(s.field=="max_eta" for s in self.scenarios) and self.lat is None:
            raise ValueError("Delivery coordinates required for ETA comparison.")
        return self

@router.post("/me/what-if")
def what_if(body:WhatIfRequest,user:User,db:Database):
    profile=user["profile"]
    source=body.model_dump(exclude={"scenarios"},exclude_none=True)
    query=select(Dish,Restaurant).join(Restaurant).where(Restaurant.city==profile.city,Restaurant.is_open.is_(True))
    def fetch(params):
        effective=Filters(**menu_params(params,profile))
        return effective.model_dump(),matches(db,query,effective)
    result=compare(source,body.scenarios,fetch)
    return {**result,"mode":"read-only independent scenarios",
            "notice":"Each case changes only one requested field from the baseline. Saved profile limits still apply. Metrics may refer to distinct dishes; ETA simulated. No search, cart, profile or order mutation."}

app.include_router(router)
