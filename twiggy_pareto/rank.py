"""Exact Pareto frontier over eligible catalogue candidates.

Minimize quantity-adjusted subtotal and simulated ETA; maximize rating.
Equal objective vectors do not dominate each other. Never change constraints.
"""
from math import isfinite
from twiggy_semantic.rank import SAFE_FIELDS

MAX_ROWS=1000

def objectives(row):
    cost,eta,rating=row["subtotal_inr"],row["eta_minutes"],row["rating"]
    if type(cost) is not int or cost<0 or type(eta) is not int or eta<0:
        raise ValueError("Valid subtotal and simulated ETA required for optimization.")
    if type(rating) not in (int,float) or not isfinite(rating) or not 0<=rating<=5:
        raise ValueError("Invalid catalogue rating.")
    return cost,eta,-rating

def dominates(a,b):
    return all(x<=y for x,y in zip(a,b)) and any(x<y for x,y in zip(a,b))

def efficient_vectors(vectors):
    """Exact 3-D skyline in O(n log n) time, O(n) space.

    Sort distinct (cost, ETA, negative rating) vectors lexicographically.
    Every potential dominator precedes the current vector. A Fenwick tree
    stores minimum negative rating for each compressed ETA prefix. A prior
    vector with no greater ETA and no greater negative rating dominates:
    at least one coordinate is strict because duplicates were removed.
    """
    unique=sorted(set(vectors))
    if not unique:
        return set()
    eta_rank={eta:i+1 for i,eta in enumerate(sorted({v[1] for v in unique}))}
    tree=[float("inf")]*(len(eta_rank)+1)
    frontier=set()
    for v in unique:
        i=eta_rank[v[1]]
        best=float("inf")
        j=i
        while j:
            best=min(best,tree[j])
            j-=j & -j
        if best>v[2]:
            frontier.add(v)
        # Keeping dominated points is safe: domination is transitive.
        while i<len(tree):
            tree[i]=min(tree[i],v[2])
            i+=i & -i
    return frontier


def pareto(rows,limit=10):
    if type(limit) is not int or not 1<=limit<=20:
        raise ValueError("Limit must be 1–20.")
    if len(rows)>MAX_ROWS:
        raise ValueError("Too many eligible candidates; narrow your filters.")
    vectors={}
    for r in rows:
        if r["id"] in vectors:
            raise ValueError("Duplicate catalogue ID.")
        vectors[r["id"]]=objectives(r)
    # Compare distinct vectors, retaining all IDs for a tied objective vector.
    efficient=efficient_vectors(vectors.values())
    front=[r for r in rows if vectors[r["id"]] in efficient]
    if not front:
        return dict(total=0,eligible_total=len(rows),dominated_total=len(rows),items=[],truncated=False)
    lo=tuple(min(v[i] for v in efficient) for i in range(3))
    hi=tuple(max(v[i] for v in efficient) for i in range(3))
    def regret(r):
        v=vectors[r["id"]]
        return tuple((v[i]-lo[i])/(hi[i]-lo[i]) if hi[i]!=lo[i] else 0.0 for i in range(3))
    def balanced_key(r):
        d=regret(r)
        return max(d),sum(d),*vectors[r["id"]],r["id"]
    balanced=sorted(front,key=balanced_key)
    preferred=[("balanced",balanced[0]),
               ("lowest price",min(front,key=lambda r:(*vectors[r["id"]],r["id"]))),
               ("fastest ETA",min(front,key=lambda r:(vectors[r["id"]][1],vectors[r["id"]][0],vectors[r["id"]][2],r["id"]))),
               ("highest rating",min(front,key=lambda r:(vectors[r["id"]][2],vectors[r["id"]][0],vectors[r["id"]][1],r["id"])))]
    labels={}
    ordered=[]
    for label,r in preferred:
        did=r["id"]
        if did not in labels:
            labels[did]=[]
            ordered.append(r)
        labels[did].append(label)
    for r in balanced:
        if r["id"] not in labels:
            labels[r["id"]]=["trade-off"]
            ordered.append(r)
    result=[]
    for r in ordered[:limit]:
        d=regret(r)
        result.append({**{k:r[k] for k in SAFE_FIELDS if k in r},
                       "pareto_labels":labels[r["id"]],
                       "pareto_evidence":{"nondominated":True,"objectives":{"subtotal_inr":r["subtotal_inr"],"eta_minutes":r["eta_minutes"],"rating":r["rating"]},
                                          "normalized_regret":{"price":round(d[0],6),"eta":round(d[1],6),"rating":round(d[2],6)},
                                          "max_regret":round(max(d),6)}})
    return dict(total=len(front),eligible_total=len(rows),dominated_total=len(rows)-len(front),items=result,truncated=len(front)>limit)
