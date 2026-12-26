"""Explicit optimization mode; reuse existing strict constraint grammar."""
from twiggy_genie.planner import Blocked
from twiggy_semantic.chat import parse_constraints

HELP="Use: pareto | veg | under 300 | no peanut | within 30 minutes. Separate each hard filter with |."

def parse(text):
    parts=[part.strip() for part in text.split("|")]
    if parts[0]!="pareto" or len(parts)>6 or any(not part for part in parts):
        raise Blocked(HELP)
    return parse_constraints(parts[1:])
