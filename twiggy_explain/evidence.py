"""Read-only explanations for actual catalogue matches, never model reasoning."""
NOTICE = "Catalogue tags are not an allergy guarantee. ETA is simulated; ranking is not a probability or confidence score."


def attach(items, filters, city, ranking):
    """Annotate only returned rows with effective filters, not raw chat or private history."""
    for index, row in enumerate(items, 1):
        checks = [
            {"label": "City", "actual": city, "required": city},
            {"label": "Quantity", "actual": row["quantity"], "required": filters.quantity},
            {"label": "Diet", "actual": "jain" if filters.diet == "jain" and row["jain_friendly"] else row["veg_type"],
             "required": filters.diet},
            {"label": "Spice", "actual": row["spice_level"], "required": f"{filters.min_spice}–{filters.max_spice}"},
        ]
        if filters.max_total is not None:
            checks.append({"label":"Budget", "actual":f"₹{row['subtotal_inr']}", "required":f"≤ ₹{filters.max_total}",
                           "headroom":f"₹{filters.max_total-row['subtotal_inr']} remaining"})
        if filters.max_eta is not None:
            checks.append({"label":"Simulated ETA", "actual":f"{row['eta_minutes']} min", "required":f"≤ {filters.max_eta} min",
                           "headroom":f"{filters.max_eta-row['eta_minutes']} min remaining"})
        if filters.exclude:
            checks.append({"label":"Catalogue tags", "actual":", ".join(row["allergens"]) or "none listed",
                           "required":"exclude "+", ".join(filters.exclude)})
        if filters.q:
            checks.append({"label":"Dish name","actual":row["name"],"required":filters.q})
        if filters.restaurant_q:
            checks.append({"label":"Restaurant","actual":row["restaurant_name"],"required":filters.restaurant_q})
        if filters.cuisine:
            checks.append({"label":"Cuisine filter","actual":row.get("cuisine", "Matched in catalogue"),"required":filters.cuisine})
        components = row.pop("_score_components", [])
        score = row.get("recommendation_score", row.get("match_score"))
        row["explanation"] = {"position":index, "ranking":ranking, "score":score, "components":components,
                              "checks":checks, "rating":row["rating"], "notice":NOTICE}
    return items
