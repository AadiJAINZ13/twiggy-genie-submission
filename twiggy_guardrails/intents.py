"""Fail-closed parsing of explicit negative food restrictions.

This is a conservative supported grammar, not a universal allergy detector.
Never treats unknown restrictions as safe. No catalogue text is parsed here.
"""
import re
import unicodedata

TAGS={"peanut":"peanut","peanuts":"peanut","egg":"egg","eggs":"egg","dairy":"dairy",
      "gluten":"gluten","soy":"soy","shellfish":"shellfish","tree nut":"tree_nut",
      "tree nuts":"tree_nut","tree_nut":"tree_nut","tree_nuts":"tree_nut"}
TERM="(?:"+"|".join(re.escape(t) for t in sorted(TAGS,key=lambda t:(-len(t),t)))+")"
HEAD=r"\b(?:no|without|avoid|exclude|allergic to|allergy to)\b"
TERM_RE=re.compile(r"("+TERM+r")(?![a-z_])")
SEPARATOR=re.compile(r"^\s*(?:,|\band\b|\bor\b|&)\s*")
# A known new instruction can terminate an allergen list. Unknown tails cannot.
BOUNDARY=re.compile(r"^(?:under\b|below\b|up to\b|within\b|budget\b|"
                    r"in\s+\d+\b|for\s+\d+\b|please\b|"
                    r"i am (?:vegetarian|veg|jain|nonveg)\b|"
                    r"i am allergic to\b|no\b|without\b|avoid\b|exclude\b|"
                    r"allergic to\b|allergy to\b)")


def normalize(raw):
    if any(unicodedata.category(ch)=="Cf" or
           (unicodedata.category(ch)=="Cc" and ch not in "\t\n\r") for ch in raw):
        raise ValueError("Invisible or control characters are unsupported.")
    return " ".join(unicodedata.normalize("NFKC",raw).lower().split())


def explicit_exclusions(text):
    raw=normalize(text)
    tags=set()
    recognized=[]
    for marker in re.finditer(HEAD,raw):
        recognized.append(marker.span())
        tail=raw[marker.end():].lstrip()
        while True:
            match=TERM_RE.match(tail)
            if not match:
                raise ValueError("Unsupported or unclear allergen restriction.")
            tags.add(TAGS[match[1]])
            tail=tail[match.end():]
            sep=SEPARATOR.match(tail)
            if sep:
                rest=tail[sep.end():]
                if TERM_RE.match(rest):
                    tail=rest
                    continue
                if not rest or BOUNDARY.match(rest) or re.match(r"^[.!?]",rest):
                    break
                raise ValueError("Unsupported extra exclusion.")
            rest=tail.lstrip()
            if not rest or rest[0] in ".!?" or BOUNDARY.match(rest):
                break
            raise ValueError("Unsupported extra exclusion.")
    suffix=re.compile(r"\b("+TERM+r")\s*[- ]\s*(free|allergy)\b")
    matches=list(suffix.finditer(raw))
    for match in matches:
        tags.add(TAGS[match[1]])
        recognized.append(match.span())
        if match[2]=="free":
            # reject e.g. "peanut free and mystery ingredient free"
            rest=raw[match.end():].lstrip()
            sep=SEPARATOR.match(rest)
            if sep:
                after=rest[sep.end():]
                if after and not suffix.match(after) and not BOUNDARY.match(after):
                    raise ValueError("Unsupported extra exclusion.")
    for marker in re.finditer(r"\b(?:free|allergy|allergies|allergic|intolerant|intolerance)\b",raw):
        if not any(start<=marker.start()<end for start,end in recognized):
            raise ValueError("Unsupported dietary or allergy restriction.")
    if re.search(r"\b(?:not|don't|dont|bina|nahi|mat)\b",raw):
        raise ValueError("Use an explicit supported allergy tag or diet.")
    return sorted(tags)
