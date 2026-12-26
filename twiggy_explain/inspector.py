"""Bounded public decision evidence, not model reasoning or raw tool output."""
from math import isfinite

def number(v):
    return v if type(v) in (int,float) and isfinite(v) else None

def metrics(data):
    return {k:number(data.get(k)) for k in ("count","min_subtotal_inr","min_eta_minutes","max_rating")}

def decision(kind,result):
    """Explicit projection: no prompts, tokens, coordinates, IDs or owner data."""
    if kind=="what_if":
        return dict(kind=kind,baseline=metrics(result["baseline"]),
                    comparisons=[dict(field=x["field"],requested=number(x["requested"]),effective=number(x["effective"]),
                                      count_delta=number(x["count_delta"]),metrics=metrics(x["metrics"]))
                                 for x in result.get("comparisons",[])[:3]
                                 if x.get("field") in ("max_total","max_eta","quantity")])
    if kind=="negotiation":
        return dict(kind=kind,baseline_count=number(result.get("baseline_count")),
                    proposals=[dict(field=p["field"],current=number(p["current"]),proposed=number(p["proposed"]),
                                    matches_at_minimum=number(p["matches_at_minimum"]))
                               for p in result.get("proposals",[])[:2] if p.get("field") in ("max_total","max_eta")])
    if kind in ("literal","semantic","graph","recommendation","pareto","alternative"):
        report=dict(kind=kind,total=number(result.get("total")))
        if kind=="graph":
            report["graph"]={k:number(result.get("graph",{}).get(k)) for k in ("nodes","edges","visited","max_depth")}
        if kind=="pareto":
            for k in ("eligible_total","dominated_total"):
                report[k]=number(result.get(k))
        return report
    raise ValueError("Unknown evidence kind")
