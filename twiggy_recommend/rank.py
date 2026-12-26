"""Explainable, deterministic content-based recommendations.

All input candidates must have passed authoritative commerce filters.
History comes solely from the current account's previously committed
simulated receipts; never from carts or other users.
"""
from collections import defaultdict
from dataclasses import dataclass
from statistics import median
import re

from twiggy_semantic.rank import SAFE_FIELDS

MAX_HISTORY=20


def dish_type(name):
    return re.sub(r"\s*\((?:regular|large|special|combo)\)\s*$","",name.casefold()).strip()


@dataclass(frozen=True)
class Taste:
    dish: dict
    cuisine: dict
    unit_price: float | None
    orders: int


def learn(orders, metadata):
    """A recency-weighted distribution over dish families and cuisines.

    Each order contributes one mass, distributed across its valid lines,
    irrespective of quantity; large group purchases cannot dominate.
    """
    types=defaultdict(float)
    cuisines=defaultdict(float)
    prices=[]
    total=0.0
    count=0
    for index,order in enumerate(orders[:MAX_HISTORY]):
        valid=[item for item in order["items"] if item["dish_id"] in metadata]
        if not valid:
            continue
        mass=0.85**index
        share=mass/len(valid)
        total+=mass
        count+=1
        for item in valid:
            meta=metadata[item["dish_id"]]
            types[dish_type(meta["name"])]+=share
            cuisines[meta["cuisine"]]+=share
            prices.append(item["unit_inr"])
    if not count:
        return Taste({}, {}, None, 0)
    return Taste({k:v/total for k,v in types.items()},
                 {k:v/total for k,v in cuisines.items()},median(prices),count)


def recommend(rows,taste,limit=10):
    ranked=[]
    for row in rows:
        rating=row["rating"]/5
        reasons=[]
        if taste.orders:
            dish=taste.dish.get(dish_type(row["name"]),0.0)
            cuisine=taste.cuisine.get(row["cuisine"],0.0)
            affinity=1-abs(row["price"]-taste.unit_price)/max(row["price"],taste.unit_price,1)
            components = [("Catalogue rating", 0.50, rating), ("Dish family preference", 0.30, dish),
                          ("Cuisine preference", 0.15, cuisine), ("Price affinity", 0.05, affinity)]
            score=0.50*rating+0.30*dish+0.15*cuisine+0.05*affinity
            if dish:
                reasons.append("Previously ordered dish type")
            if cuisine:
                reasons.append("Cuisine from your recent simulated orders")
            if affinity>=0.8:
                reasons.append("Similar per-serving price to your recent orders")
        else:
            score=rating
            components = [("Catalogue rating", 1.0, rating)]
        if row["rating"]>=4:
            reasons.append("High catalogue rating")
        if not reasons:
            reasons.append("Matches your current search and profile filters")
        ranked.append({**{k:row[k] for k in SAFE_FIELDS if k in row},"recommendation_score":round(score,6),
                       "recommendation_reasons":reasons,
                       "_score_components":[dict(label=label,weight=weight,contribution=round(weight*value,6))
                                            for label,weight,value in components]})
    ranked.sort(key=lambda x:(-x["recommendation_score"],-x["rating"],x["subtotal_inr"],
                              x["eta_minutes"] if x["eta_minutes"] is not None else 10**9,x["id"]))
    return {"total":len(ranked),"items":ranked[:limit]}
