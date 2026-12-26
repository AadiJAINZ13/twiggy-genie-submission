"""Typed, bounded independent scenarios. No implicit constraint adoption."""
import re
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator

BOUNDS={"max_total":(0,10_000_000),"max_eta":(1,1440),"quantity":(1,100)}
LABELS={"budget":"max_total","eta":"max_eta","quantity":"quantity"}
HELP="Use: what if budget 500 | eta 40 | quantity 3. Each comparison changes one field independently."

class Scenario(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    field:Literal["max_total","max_eta","quantity"]
    value:int
    @model_validator(mode="after")
    def bounds(self):
        lo,hi=BOUNDS[self.field]
        if not lo<=self.value<=hi:
            raise ValueError("Scenario value out of bounds.")
        return self

def validate_scenarios(scenarios):
    if not 1<=len(scenarios)<=3 or len({s.field for s in scenarios})!=len(scenarios):
        raise ValueError("Provide 1–3 independent scenarios, one per field.")
    return scenarios

def parse(text):
    if not text.startswith("what if "):
        raise ValueError(HELP)
    parts=text.removeprefix("what if ").split("|")
    scenarios=[]
    if len(parts)>3:
        raise ValueError(HELP)
    for part in parts:
        m=re.fullmatch(r"\s*(budget|eta|quantity)\s+([0-9]{1,8})\s*",part)
        if not m:
            raise ValueError(HELP)
        scenarios.append(Scenario(field=LABELS[m[1]],value=int(m[2])))
    return validate_scenarios(scenarios)

def summary(rows):
    """Separate extrema; never imply they belong to the same dish."""
    etas=[r["eta_minutes"] for r in rows if r["eta_minutes"] is not None]
    return dict(count=len(rows),min_subtotal_inr=min((r["subtotal_inr"] for r in rows),default=None),
                min_eta_minutes=min(etas,default=None),max_rating=max((r["rating"] for r in rows),default=None))

def compare(original,scenarios,query):
    """Query returns (effective filter dict, eligible rows), independently."""
    scenarios=validate_scenarios(scenarios)
    source=original.copy()
    effective,rows=query(source.copy())
    baseline=summary(rows)
    comparisons=[]
    for s in scenarios:
        effective_alt,alt=query({**source,s.field:s.value})
        metrics=summary(alt)
        comparisons.append(dict(field=s.field,requested=s.value,effective=effective_alt.get(s.field),
                                baseline_effective=effective.get(s.field),metrics=metrics,
                                count_delta=metrics["count"]-baseline["count"]))
    return dict(baseline=baseline,comparisons=comparisons)
