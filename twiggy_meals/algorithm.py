"""Exact, bounded group meal optimisation over trusted catalogue rows.

One catalogue serving per guest; no nutritional or portion-size guarantee.
Objective: sum of rating points plus a modest bonus for distinct dishes.
Ties: lower spend, then stable dish identifiers. Restaurants never mix.
"""
from collections import defaultdict
from dataclasses import dataclass

MAX_PEOPLE = 6
MAX_BUDGET = 5000
VARIETY_BONUS = 40


@dataclass(frozen=True, slots=True)
class State:
    score: int
    lines: tuple[tuple[str, int], ...]


def best_meals(rows, people: int, budget: int, limit: int = 3):
    if type(people) is not int or not 1 <= people <= MAX_PEOPLE:
        raise ValueError("Select 1-6 people")
    if type(budget) is not int or not 0 <= budget <= MAX_BUDGET:
        raise ValueError("Select budget 0-5000 INR")
    grouped = defaultdict(list)
    by_id = {}
    for row in rows:
        if row["id"] in by_id:
            raise ValueError("Duplicate dish ID")
        by_id[row["id"]] = row
        if 0 <= row["price"] <= budget:
            grouped[row["restaurant_id"]].append(row)
    found = []
    for restaurant, menu in sorted(grouped.items()):
        # Each dish is processed once, choosing quantity 0..remaining seats.
        # States are keyed by (servings, subtotal in integer rupees).
        dp = {(0, 0): State(0, ())}
        for dish in sorted(menu, key=lambda x: x["id"]):
            nxt = dict(dp)
            unit, rating = dish["price"], round(dish["rating"] * 100)
            for (count, cost), state in dp.items():
                for qty in range(1, people - count + 1):
                    amount = cost + qty * unit
                    if amount > budget:
                        break
                    key = (count + qty, amount)
                    candidate = State(state.score + qty * rating + VARIETY_BONUS,
                                      state.lines + ((dish["id"], qty),))
                    prior = nxt.get(key)
                    if prior is None or (-candidate.score, candidate.lines) < (-prior.score, prior.lines):
                        nxt[key] = candidate
            dp = nxt
        candidates = [(cost, state) for (count, cost), state in dp.items() if count == people]
        if not candidates:
            continue
        cost, state = min(candidates, key=lambda x: (-x[1].score, x[0], x[1].lines))
        lines = [{**by_id[key], "quantity": qty, "subtotal_inr": qty * by_id[key]["price"]}
                 for key, qty in state.lines]
        found.append(dict(restaurant_id=restaurant, restaurant_name=lines[0]["restaurant_name"],
                          total_inr=cost, score=state.score, people=people,
                          eta_minutes=max(i["eta_minutes"] for i in lines), items=lines))
    return sorted(found, key=lambda x: (-x["score"], x["total_inr"], x["eta_minutes"],
                                        x["restaurant_id"]))[:limit]
