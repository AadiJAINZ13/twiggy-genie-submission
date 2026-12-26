"""Pareto improvements: strictly cheaper or faster, never worse on either axis."""
def rank(current, candidates, limit=5):
    eligible = []
    for candidate in candidates:
        if candidate["dish_id"] == current["dish_id"]:
            continue
        saved = current["total_inr"] - candidate["total_inr"]
        faster = current["eta_minutes"] - candidate["eta_minutes"]
        if saved < 0 or faster < 0 or not (saved or faster):
            continue
        eligible.append(dict(candidate, savings_inr=saved, saved_minutes=faster))
    eligible.sort(key=lambda x:(-x["savings_inr"],-x["saved_minutes"],-x["rating"],x["dish_id"]))
    return eligible[:limit]
