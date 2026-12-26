"""Deterministic feedback adaptation (not model training)."""
from collections import defaultdict
from twiggy_recommend.rank import dish_type
from twiggy_semantic.rank import SAFE_FIELDS

MAX_FEEDBACK=100

def rank(rows,votes,families,limit=10):
    buckets=defaultdict(list)
    for did,value in votes.items():
        if did in families:
            buckets[families[did]].append(value)
    ranked=[]
    for r in rows:
        rating=r["rating"]/5
        family=dish_type(r["name"])
        vote=votes.get(r["id"])
        if vote is not None:
            preference=(vote+1)/2
            reason="You marked this dish "+("liked" if vote==1 else "disliked")
        elif family in buckets:
            preference=(sum(buckets[family])/len(buckets[family])+1)/2
            reason="Inferred preference from your feedback on the same dish-name family"
        else:
            preference=0.5
            reason="No feedback for this dish or its name family"
        if votes:
            score=0.75*rating+0.25*preference
            components=[dict(label="Catalogue rating",weight=.75,contribution=round(.75*rating,6)),
                        dict(label="Explicit feedback signal",weight=.25,contribution=round(.25*preference,6))]
        else:
            score=rating
            reason="No feedback saved; catalogue rating only"
            components=[dict(label="Catalogue rating",weight=1.,contribution=round(rating,6))]
        ranked.append({**{k:r[k] for k in SAFE_FIELDS if k in r},"recommendation_score":round(score,6),
                       "recommendation_reasons":[reason],"_score_components":components})
    ranked.sort(key=lambda x:(-x["recommendation_score"],-x["rating"],x["subtotal_inr"],
                              x["eta_minutes"] if x["eta_minutes"] is not None else 10**9,x["id"]))
    return dict(total=len(ranked),items=ranked[:limit])
