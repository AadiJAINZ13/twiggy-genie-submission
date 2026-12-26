"""Deterministic, explainable ranking of already eligible substitute dishes."""
import re
from twiggy_semantic.rank import SAFE_FIELDS

FAMILIES = {
    "rice meals": {"rice","biryani","pulao","khichdi"},
    "south Indian breakfast": {"dosa","idli","upma","uttapam","vada","poha"},
    "paneer dishes": {"paneer"},
    "flatbreads": {"roti","naan","paratha","kulcha","bhatura","bhature"},
    "noodles and pasta": {"noodle","noodles","pasta","spaghetti"},
    "desserts": {"cake","halwa","kheer","jalebi","kulfi","rasmalai","gulab","ice cream"},
    "street snacks": {"samosa","pakora","chaat","tikki","pav","dabeli"},
}
STOP={"regular","large","small","combo","special","mini","with","and","the","a"}


def tokens(value):
    return set(re.findall(r"[a-z]+", value.lower()))-STOP


def families(words):
    return {family for family, terms in FAMILIES.items()
            if any(set(term.split()) <= words for term in terms)}


def rank(rows, requested, limit):
    original=tokens(requested)
    groups=families(original)
    out=[]
    for row in rows:
        words=tokens(row["name"])
        shared=original & words
        related=groups & families(words)
        tier=2 if shared else 1 if related else 0
        reasons=[]
        if shared:
            reasons.append("Shared dish-name terms: "+", ".join(sorted(shared)))
        if related:
            reasons.append("Related food family: "+", ".join(sorted(related)))
        if not reasons:
            reasons.append("Different dish; no verified similarity")
        safe={k:row[k] for k in SAFE_FIELDS if k in row}
        out.append((tier,len(shared),len(related),safe,reasons))
    out.sort(key=lambda x:(-x[0],-x[1],-x[2],-x[3]["rating"],
                           x[3]["subtotal_inr"],x[3]["eta_minutes"] if x[3]["eta_minutes"] is not None else 10**9,x[3]["id"]))
    return [{"alternative_kind":("shared name terms" if tier==2 else "related family" if tier==1 else "different dish"),
             "alternative_reasons":reasons,**row} for tier,_,_,row,reasons in out[:limit]]
