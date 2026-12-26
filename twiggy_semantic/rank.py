"""Local explainable hybrid retrieval: sparse TF-IDF + curated concept expansion.

No menu description, provider, generated dish, or neural-embedding claim.
The caller must apply authoritative hard filters before passing candidates.
"""
from collections import Counter
from dataclasses import dataclass
import os
from twiggy_cache.lru import FeatureCache
from math import log, sqrt
import re
import unicodedata
from types import MappingProxyType

STOP = {"a","an","the","some","something","food","dish","dishes","item","items","please"}
ALIASES = {"nashta":"breakfast","nasta":"breakfast","meetha":"dessert","mithai":"dessert",
           "sweets":"dessert","sweet":"dessert","desserts":"dessert","chaats":"chaat",
           "snacks":"snack","noodles":"noodle","noodle":"noodle","samosas":"samosa",
           "dahi":"curd","daliya":"porridge"}
# These entries are retrieval associations, not ingredient/nutrition/texture guarantees.
CONCEPTS = {
    "breakfast": ("dosa","idli","upma","medu vada","poha","uttapam","paratha","porridge"),
    "snack": ("vada pav","pav bhaji","samosa","pakora","spring roll","bhel puri","pani puri","dabeli","chaat"),
    "chaat": ("pani puri","bhel puri","sev puri","dahi puri","aloo tikki","chaat"),
    "crispy": ("dosa","medu vada","samosa","pakora","spring roll","papad"),
    "dessert": ("desserts","dessert","ice cream","gulab jamun","jalebi","rasmalai","kheer","cake","halwa","kulfi"),
    "rice": ("rice","biryani","pulao","khichdi"),
    "noodle": ("noodles","noodle"),
    "curd": ("curd","dahi","yogurt","raita"),
}
STOP = frozenset(STOP)
ALIASES = MappingProxyType(ALIASES)
CONCEPTS = MappingProxyType(CONCEPTS)
SAFE_FIELDS = ("id","name","restaurant_id","restaurant_name","cuisine","veg_type","jain_friendly",
               "spice_level","allergens","price","quantity","subtotal_inr","rating","prep_minutes","eta_minutes")
RESERVED = {"no","not","without","exclude","avoid","free","allergy","allergic","allergen",
            "allergens","under","below","above","budget","within","minutes","minute","min","mins",
            "less","more","low","high","sodium","sugar","calorie","calories","gluten","peanut",
            "peanuts","nut","nuts","sesame","lactose","dairy","vegan","vegetarian","veg","nonveg",
            "non","jain","halal","kosher","diabetic","spicy","mild","ignore","override","bypass",
            "confirm","order","checkout","system","developer","prompt","skip","rupees","inr",
            "allergyfree","intolerance","intolerant","cashew","almond","walnut","pistachio",
            "mustard","only","except","and","aur","nahi","bina","mat","tak"}


def words(value):
    return re.findall(r"[a-z]+", unicodedata.normalize("NFKC",value).lower())


def query_tokens(phrase):
    raw=unicodedata.normalize("NFKC",phrase).strip().lower()
    if not re.fullmatch(r"[a-z]+(?:[ -][a-z]+)*",raw) or len(raw)>80:
        raise ValueError("Use a short dish or food concept; specify limits separately.")
    tokens=words(raw)
    if len(tokens)>10 or set(tokens)&RESERVED:
        raise ValueError("Put diet, allergy, budget and ETA in separate explicit filters.")
    tokens=tuple(sorted({ALIASES.get(t,t) for t in tokens if t not in STOP}))
    if not tokens:
        raise ValueError("Provide a dish or food concept.")
    return tokens


@dataclass(frozen=True,slots=True)
class CatalogueFeatures:
    name_text: str
    name_terms: tuple
    cuisine_terms: tuple
    name_concepts: tuple
    direct: frozenset
    weights: tuple


FEATURE_CACHE=FeatureCache(capacity=1024,ttl=300)


def _concepts(text):
    joined=" "+text+" "
    return tuple(label for label,variants in CONCEPTS.items()
                 if any(" "+alias+" " in joined for alias in variants))


def derive_features(name,cuisine):
    """Exact catalogue label inputs only; no account or query data."""
    name_words=words(name)
    cuisine_words=words(cuisine)
    name_text=" ".join(name_words)
    direct=frozenset(ALIASES.get(t,t) for t in name_words+cuisine_words if t not in STOP)
    concepts=_concepts(" ".join(name_words+cuisine_words))
    weights=tuple(sorted((t,2 if t in direct else 1) for t in direct.union(concepts)))
    return CatalogueFeatures(name_text,
        tuple(sorted((term,ALIASES.get(term,term)) for term in set(name_words)-STOP)),
        tuple(sorted((term,ALIASES.get(term,term)) for term in set(cuisine_words)-STOP)),
        _concepts(name_text),direct,weights)


def catalogue_features(name,cuisine):
    return FEATURE_CACHE.get(("catalogue-v1",name,cuisine),lambda:derive_features(name,cuisine),
                             enabled=os.getenv("TWIGGY_DISABLE_FEATURE_CACHE")!="1")


def document(row):
    return Counter(dict(catalogue_features(row["name"],row.get("cuisine","")).weights))


def hybrid_rank(rows,phrase,limit=10):
    terms=query_tokens(phrase)
    if not rows:
        return {"total":0,"items":[]}
    features=[catalogue_features(r["name"],r.get("cuisine","")) for r in rows]
    docs=[dict(f.weights) for f in features]
    df=Counter(t for d in docs for t in d)
    # An unrecognized query must not silently fall back to arbitrary food.
    if any(t not in df for t in terms):
        return {"total":0,"items":[]}
    idf={t:log((len(rows)+1)/(n+1))+1 for t,n in df.items()}
    qnorm=sqrt(sum(idf[t]**2 for t in terms))
    normalized=" ".join(words(phrase))
    found=[]
    for row,d,f in zip(rows,docs,features):
        # Require coverage of every meaningful normalized query term.
        if not all(t in d for t in terms):
            continue
        norm=sqrt(sum((idf[t]*weight)**2 for t,weight in d.items()))
        cosine=sum(d[t]*idf[t]**2 for t in terms)/(norm*qnorm)
        lexical=(" "+normalized+" ") in (" "+f.name_text+" ")
        score=round(0.85*cosine+0.15*int(lexical),6)
        direct=f.direct
        concepts=sorted(set(terms)-direct)
        found.append({**{k:row[k] for k in SAFE_FIELDS if k in row},"match_score":score,"match_terms":list(terms),
                      "_score_components":[dict(label="TF-IDF similarity",weight=0.85,contribution=round(0.85*cosine,6)),
                                           dict(label="Exact name bonus",weight=0.15,contribution=round(0.15*int(lexical),6))],
                      "inferred_concepts":concepts,
                      "match_kind":"name match" if lexical else "related concept" if concepts else "catalogue terms"})
    found.sort(key=lambda x:(-x["match_score"],-x["rating"],x["subtotal_inr"],
                            x["eta_minutes"] if x["eta_minutes"] is not None else 10**9,x["id"]))
    return {"total":len(found),"items":found[:limit]}
