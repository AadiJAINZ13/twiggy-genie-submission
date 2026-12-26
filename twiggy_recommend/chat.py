"""Explicit recommendation request grammar."""
from twiggy_genie.planner import Blocked
from twiggy_semantic.chat import parse_constraints

HELP=("Use: recommend | veg | under 300 | no peanut. "
      "This uses your recent simulated orders. Use recommend rated for rating-only mode. "
      "Separate optional hard filters with |.")


def parse(text):
    parts=[p.strip() for p in text.split("|")]
    if parts[0] not in ("recommend","recommend rated") or len(parts)>6 or any(not p for p in parts):
        raise Blocked(HELP)
    return parts[0]=="recommend",parse_constraints(parts[1:])
