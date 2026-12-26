"""Explicit semantic discovery grammar; filters never inferred from similarity."""
from step10.context import refine
from twiggy_genie.planner import Blocked, Plan
from .rank import query_tokens

HELP=("Use: discover nashta | veg | under 300 | no peanut | within 30 minutes. "
      "Separate the food concept and each hard filter with |. Use new search to reset.")

def parse(text):
    parts=[p.strip() for p in text.removeprefix("discover ").split("|")]
    if not 1<=len(parts)<=6 or any(not p for p in parts):
        raise Blocked(HELP)
    phrase=parts[0]
    try:
        query_tokens(phrase)
    except ValueError as error:
        raise Blocked(HELP) from error
    return phrase,parse_constraints(parts[1:])


def parse_constraints(parts):
    if len(parts)>5 or any(not part.strip() for part in parts):
        raise Blocked(HELP)
    plan=Plan()
    diet=None
    edits=[]
    for part in parts:
        if part in ("veg","vegetarian","jain","egg","nonveg","any"):
            if diet is not None:
                raise Blocked("Choose one diet.")
            diet="veg" if part=="vegetarian" else part
        else:
            # No unstructured clauses or dish substitution masquerading as constraints.
            if not part.startswith(("under ","below ","up to ","budget ","within ","no ","without ",
                                    "exclude ","avoid ","quantity ","for ","spicy")):
                raise Blocked(HELP)
            edits.append(part)
    if diet is not None:
        plan.diet=diet
    if edits:
        plan=refine(plan.model_dump(),", ".join(edits))
    if plan.q:
        raise Blocked(HELP)
    return plan
