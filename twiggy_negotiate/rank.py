"""Pure minimum feasible adjustment calculation.

The caller independently filters candidates while releasing only the named
request constraint. Saved profile budget and all other restrictions stay.
"""
def proposals(baseline_count,request_budget,request_eta,profile_budget,budget_rows,eta_rows):
    if baseline_count:
        return []
    offered=[]
    if request_budget is not None:
        costs=[r["subtotal_inr"] for r in budget_rows if type(r["subtotal_inr"]) is int
               and request_budget<r["subtotal_inr"]<=10_000_000
               and (profile_budget is None or r["subtotal_inr"]<=profile_budget)]
        if costs:
            value=min(costs)
            offered.append(dict(field="max_total",current=request_budget,proposed=value,
                                matches_at_minimum=sum(c<=value for c in costs),unit="INR"))
    if request_eta is not None:
        minutes=[r["eta_minutes"] for r in eta_rows if type(r["eta_minutes"]) is int
                 and request_eta<r["eta_minutes"]<=1440]
        if minutes:
            value=min(minutes)
            offered.append(dict(field="max_eta",current=request_eta,proposed=value,
                                matches_at_minimum=sum(t<=value for t in minutes),unit="minutes"))
    return offered
