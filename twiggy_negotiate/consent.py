"""Validate an exact chat approval against a freshly revalidated proposal."""
from twiggy_genie.planner import Plan,Blocked

def accepted_plan(filters,offer,field,value,fresh):
    if not offer or offer[0]!=filters or field not in ("max_total","max_eta"):
        raise Blocked("No current negotiation offer. Type negotiate again.")
    old=filters.get(field)
    if type(value) is not int or type(old) is not int or value<=old:
        raise Blocked("Approval must match an offered increase.")
    def present(items):
        return any(p.get("field")==field and p.get("current")==old and p.get("proposed")==value
                   and type(p.get("proposed")) is int and p.get("matches_at_minimum",0)>0 for p in items)
    if not present(offer[1]) or fresh.get("baseline_count")!=0 or not present(fresh.get("proposals",[])):
        raise Blocked("Offer changed or approval does not match. Type negotiate again.")
    return Plan.model_validate({**filters,field:value})
