"""Explicit group-plan command grammar. Reject unknown free-form constraints."""
import re

HELP = ("Use: meal for 4 under 800 veg no peanut within 30 minutes. "
        "Choose 1-6 people, whole rupees up to 5000, optional veg/jain/egg/nonveg, "
        "one optional no-allergen list, and optional ETA. No order is placed.")
TAGS = {"peanut": "peanut", "peanuts": "peanut", "dairy": "dairy",
        "egg": "egg", "eggs": "egg", "gluten": "gluten", "soy": "soy",
        "shellfish": "shellfish", "tree nut": "tree_nut", "tree nuts": "tree_nut"}


def parse(text):
    tags = "|".join(sorted(TAGS, key=lambda t: (-len(t), t)))
    pat = (rf"meal for ([1-6]) (under|up to) (?:₹|rs ?|inr )?(\d{{1,4}})"
           rf"(?: (veg|vegetarian|jain|egg|nonveg))?"
           rf"(?: no ((?:{tags})(?:,\s*(?:{tags}))*))?"
           rf"(?: within (\d{{1,4}}) (?:min|minutes))?")
    match = re.fullmatch(pat, " ".join(text.split()))
    if not match:
        raise ValueError(HELP)
    people, cmp, amount, diet, exclusions, eta = match.groups()
    budget = int(amount) - (cmp == "under")
    if not 1 <= budget <= 5000 or eta is not None and not 1 <= int(eta) <= 1440:
        raise ValueError(HELP)
    return dict(people=int(people), max_total=budget,
                diet="veg" if diet == "vegetarian" else diet or "any",
                exclude=sorted(set(TAGS[s.strip()] for s in exclusions.split(","))) if exclusions else [],
                max_eta=int(eta) if eta else None)
