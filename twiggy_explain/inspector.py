"""Bounded public decision evidence, not model reasoning or raw tool output."""
from math import isfinite

def number(v):
    return v if type(v) in (int,float) and isfinite(v) else None

def metrics(data):
    return {k:number(data.get(k)) for k in ("count","min_subtotal_inr","min_eta_minutes","max_rating")}

AVAILABILITY_STAGES = {
    "city": "Catalogue city",
    "open": "Open restaurants",
    "name_cuisine_restaurant": "Dish, cuisine or restaurant match",
    "diet": "Diet preference",
    "allergens": "Catalogue allergen exclusions",
    "spice": "Spice preference",
    "budget": "Total budget",
    "eta": "Delivery ETA",
}


def availability_report(counts):
    """Validate and project only monotonic integer counts; never raw candidates."""
    if not isinstance(counts, dict):
        return None
    stages = {key: counts.get(key) for key in AVAILABILITY_STAGES}
    values = list(stages.values())
    if (any(type(v) is not int or v < 0 for v in values)
            or any(b > a for a, b in zip(values, values[1:]))
            or values[-1] != 0):
        return None
    return {"stages": stages, "first_blocker": next(k for k, v in stages.items() if v == 0)}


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
                    joint=[{k:number(p.get(k)) for k in ("max_total","max_eta","extra_inr","extra_minutes")}
                           for p in result.get("joint",[])[:3]],
                    proposals=[dict(field=p["field"],current=number(p["current"]),proposed=number(p["proposed"]),
                                    matches_at_minimum=number(p["matches_at_minimum"]))
                               for p in result.get("proposals",[])[:2] if p.get("field") in ("max_total","max_eta")])
    if kind in ("literal","semantic","graph","recommendation","pareto","alternative"):
        report=dict(kind=kind,total=number(result.get("total")))
        if kind=="literal" and report["total"] == 0:
            raw = result.get("availability")
            if isinstance(raw, dict):
                evidence = availability_report(raw.get("stages"))
                if evidence is not None:
                    report["availability"] = evidence
        if kind=="graph":
            report["graph"]={k:number(result.get("graph",{}).get(k)) for k in ("nodes","edges","visited","max_depth")}
        if kind=="pareto":
            for k in ("eligible_total","dominated_total"):
                report[k]=number(result.get(k))
        return report
    raise ValueError("Unknown evidence kind")
