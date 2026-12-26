"""Bounded Roman-Hindi search grammar. All text must be consumed.

Finite aliases only, no fuzzy matching of exclusions, no action translation,
no model-dependent recovery, and no arbitrary numeric inference.
"""
import re
from twiggy_guardrails.intents import normalize, TAGS

SIGNAL = re.compile(r"\b(?:mujhe|mujhko|mujko|chahiye|chahie|dikhao|bina|nahi|rupaye|rupay|rupey|rupaya|tak|mein|andar|shakahari|shaakahari|aur|sirf|tikha|dosaa|biriyani|biryaani|piza)\b")
DISHES = {x:x for x in (
    "masala dosa","mysore masala dosa","chicken biryani","paneer biryani",
    "egg fried rice","prawn curry","paneer tikka","dosa","paneer","idli",
    "biryani","pizza","pasta","burger","noodles","tikka","curry","rice",
    "dal","roti","samosa","cake")}
DISHES.update({"biriyani":"biryani","biryaani":"biryani","dosaa":"dosa","piza":"pizza",
               "chicken biriyani":"chicken biryani","paneer biriyani":"paneer biryani"})
# Explicit plural aliases, not suffix chopping or fuzzy ingredient matching.
DISHES.update({"dosas":"dosa","masala dosas":"masala dosa","mysore masala dosas":"mysore masala dosa",
               "idlis":"idli","samosas":"samosa","rotis":"roti","pizzas":"pizza",
               "burgers":"burger","cakes":"cake","biryanis":"biryani",
               "chicken biryanis":"chicken biryani","paneer biryanis":"paneer biryani"})
DIETS={"non veg":"nonveg","non-veg":"nonveg","nonveg":"nonveg","shakahari":"veg",
       "shaakahari":"veg","vegetarian":"veg","veg":"veg","jain":"jain"}
CUISINES={"south indian":"South Indian","north indian":"North Indian",
          "chinese":"Chinese","street food":"Street Food","dessert":"Desserts","desserts":"Desserts"}
NUMBERS={"ek":1,"do":2,"teen":3,"char":4,"chaar":4,"one":1,"two":2,"three":3,"four":4}
N=r"[0-9]{1,7}"
Q=r"(?:ek|do|teen|char|chaar|one|two|three|four|[0-9]{1,3})"
MONEY=r"(?:rupaye|rupay|rupey|rupaya|rupees?|rs\.?|inr|₹)"
MINUTES=r"(?:minutes?|mins?)"
EXCLUSIONS={**TAGS,"moongfali":"peanut","moongphali":"peanut","anda":"egg","ande":"egg"}

def alternation(values):
    return "(?:"+"|".join(re.escape(x) for x in sorted(values,key=lambda x:(-len(x),x)))+")"

D=alternation(DISHES)
A=alternation(EXCLUSIONS)
# Every rule is anchored at the current token and ends at a word boundary
# or end of input. Unknown or contradictory material rejects the entire plan.
RULES=(
    ("eta", rf"(?:within|in|max|eta) ({N})\s*{MINUTES}"),
    ("eta", rf"({N})\s*{MINUTES} (?:ke andar|mein|me|tak)"),
    ("budget_strict", rf"(?:under|below|less than) (?:{MONEY}\s*)?({N})(?:\s*{MONEY})?"),
    ("budget_strict", rf"({N})\s*{MONEY} se kam"),
    ("budget", rf"(?:up to|at most|max|budget) (?:{MONEY}\s*)?({N})(?:\s*{MONEY})?(?: tak| ke andar)?"),
    ("budget", rf"({N})\s*{MONEY} ke budget mein"),
    ("budget", rf"(?:{MONEY}\s*)?({N})(?:\s*{MONEY})? (?:tak|ke andar)"),
    ("exclude", rf"(?:bina|no|without|exclude|avoid) ({A}(?: (?:aur|and|or) {A})*)"),
    ("exclude_suffix", rf"({A}) nahi"),
    ("quantity_diet_dish", rf"({Q}) ({alternation(DIETS)}) ({D})"),
    ("quantity_dish", rf"({Q}) ({D})"),
    ("quantity", rf"(?:quantity|qty) ({Q})"),
    ("dish", rf"({D})"),
    ("diet", rf"({alternation(DIETS)})"),
    ("cuisine", rf"({alternation(CUISINES)})"),
    ("spice", r"(?:teekha|tikha|spicy)"),
    ("filler", r"(?:mujhe|mujhko|mujko|chahiye|chahie|dikhao|please|kripya|sirf|khana|khaana|food|meals?|dishes?|options?)"),
    ("connector", r"(?:aur|and)"),
)
COMPILED=tuple((kind,re.compile(pattern+r"(?=\s|$)")) for kind,pattern in RULES)


def parse_hinglish(text):
    """Return explicit editable fields, None for non-Hinglish, or ValueError."""
    raw=normalize(text)
    if re.search(r"[\u0900-\u097f]",raw):
        raise ValueError("Use Roman-Hindi or English search preferences.")
    if not SIGNAL.search(raw):
        return None
    if len(raw)>600 or re.search(r"\d[,.]\d",raw):
        raise ValueError("Invalid numeric format.")
    raw=raw.strip(" .!?")
    # Commas are explicit separators; don't accept empty clauses.
    if re.search(r"(?:^|,)\s*(?:,|$)",raw):
        raise ValueError("Empty clause.")
    raw=raw.replace(",", " ")
    fields={}
    connector=False
    def put(key,value):
        if key in fields:
            raise ValueError("Repeated or conflicting field.")
        fields[key]=value
    def quantity(token):
        return NUMBERS[token] if token in NUMBERS else int(token)
    while raw.strip():
        raw=raw.lstrip()
        for kind,pattern in COMPILED:
            match=pattern.match(raw)
            if match:
                break
        else:
            raise ValueError("Unrecognized Hinglish clause.")
        raw=raw[match.end():]
        if kind=="connector":
            if not fields or connector:
                raise ValueError("Incomplete connector.")
            connector=True
            continue
        if kind=="filler":
            if connector:
                raise ValueError("Incomplete filter after connector.")
            continue
        connector=False
        if kind in ("budget","budget_strict"):
            put("max_total",int(match[1])-int(kind=="budget_strict"))
        elif kind=="eta":
            put("max_eta",int(match[1]))
        elif kind.startswith("exclude"):
            names=re.split(r" (?:aur|and|or) ",match[1])
            fields["exclude"]=sorted(set(fields.get("exclude",[]))|{EXCLUSIONS[x] for x in names})
        elif kind in ("quantity","quantity_dish","quantity_diet_dish"):
            put("quantity",quantity(match[1]))
            if kind=="quantity_diet_dish":
                put("diet",DIETS[match[2]])
                put("q",DISHES[match[3]])
            elif kind=="quantity_dish":
                put("q",DISHES[match[2]])
        elif kind=="dish":
            put("q",DISHES[match[1]])
        elif kind=="diet":
            put("diet",DIETS[match[1]])
        elif kind=="cuisine":
            put("cuisine",CUISINES[match[1]])
        elif kind=="spice":
            put("min_spice",4)
    if connector or not fields or set(fields)=={"quantity"}:
        raise ValueError("Specify a complete search preference.")
    return fields
