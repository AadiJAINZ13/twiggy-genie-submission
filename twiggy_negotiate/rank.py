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


def joint_frontier(rows, budget, eta, profile_cap):
    """Cheapest, fastest and balanced two-cap repairs. O(n log n) time."""
    pairs=set()
    for row in rows:
        c,t=row["subtotal_inr"],row["eta_minutes"]
        if (type(c) is int and type(t) is int and budget<c<=10_000_000
                and eta<t<=1440 and (profile_cap is None or c<=profile_cap)):
            pairs.add((c,t))
    front=[]
    for c,t in sorted(pairs):
        if not front or t<front[-1][1]:
            front.append((c,t))
    if not front: return []
    # Minimize worst proportional increase. Cross multiply to avoid floating ties.
    def regret(pair):
        c,t=pair
        return max((c-budget)*eta,(t-eta)*max(1,budget)),c,t
    picks=dict.fromkeys([front[0],front[-1],min(front,key=regret)])
    return [dict(max_total=c,max_eta=t,extra_inr=c-budget,extra_minutes=t-eta)
            for c,t in picks]
