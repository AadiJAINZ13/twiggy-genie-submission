"""Fit a private, in-memory character retrieval index on verified menu names only."""
from collections import Counter
from functools import lru_cache
from math import log, sqrt, exp
import re

def grams(s):
    s = '^' + s + '$'
    return Counter(s[i:i+k] for k in (2,3) for i in range(len(s)-k+1))

class MenuIndex:
    def __init__(self,names):
        self.names = sorted(set(names))
        df=Counter(g for name in self.names for g in grams(name))
        self.idf={g:1+log((1+len(self.names))/(1+n)) for g,n in df.items()}
        self.vectors={name:self.vector(name) for name in self.names}
        self.weights=self.fit_verifier()
        self.trie={}
        for name in self.names:
            node=self.trie
            for token in name.split():
                node=node.setdefault(token,{})
            node[None]=name

    def vector(self,s):
        v={g:n*self.idf.get(g,1) for g,n in grams(s).items()}
        norm=sqrt(sum(x*x for x in v.values())) or 1
        return {g:x/norm for g,x in v.items()}

    def exact(self,text):
        words=text.split()
        hits=[]
        i=0
        while i<len(words):
            node=self.trie
            best=None
            for j in range(i,len(words)):
                node=node.get(words[j])
                if not node: break
                if None in node: best=(node[None],j+1)
            if best:
                hits.append(best[0])
                i=best[1]
            else: i+=1
        return list(dict.fromkeys(hits))

    def rank(self,phrase):
        q=self.vector(phrase)
        return sorted(((sum(v.get(g,0)*w for g,w in q.items()),name)
                       for name,v in self.vectors.items()),reverse=True)

    @staticmethod
    def features(phrase,name,score):
        return (1.,score,min(len(phrase),len(name))/max(len(phrase),len(name)),
                float(phrase[:1]==name[:1]),float(phrase[-1:]==name[-1:]))

    def fit_verifier(self):
        # Positive single-deletion examples and their closest incorrect names.
        # Never train on user text, orders, descriptions or evaluation intents.
        examples=[]
        for name in self.names:
            i=len(name)//2
            phrase=name[:i]+name[i+1:]
            ranked=self.rank(phrase)
            for target in (1,0):
                pair=next(((score,n) for score,n in ranked if (n==name)==target),None)
                if pair:
                    examples.append((self.features(phrase,pair[1],pair[0]),target))
        w=[0.]*5
        for epoch in range(80):
            for x,y in examples:
                error=y-self.predict(w,x)
                for j,v in enumerate(x):
                    w[j]+=.08*(error*v-.0005*w[j])
        return tuple(w)

    @staticmethod
    def predict(w,x):
        return 1/(1+exp(-sum(a*b for a,b in zip(w,x))))

    def suggest(self,phrase):
        # A unique adjacent swap is deterministic. Still only ask a question.
        swaps={phrase[:i]+phrase[i+1]+phrase[i]+phrase[i+2:] for i in range(len(phrase)-1)
               if phrase[i]!=phrase[i+1] and " " not in phrase[i:i+2]}
        matches=swaps.intersection(self.vectors)
        if len(matches)==1: return next(iter(matches))
        scores=self.rank(phrase)
        if not scores: return
        score,name=scores[0]
        margin=score-scores[1][0] if len(scores)>1 else score
        confidence=self.predict(self.weights,self.features(phrase,name,score))
        if score>=.48 and margin>=.10 and confidence>=.70:
            return name

@lru_cache(maxsize=1)
def menu():
    from twiggy_catalog.__main__ import read_source
    _,rows,_=read_source()
    return MenuIndex(d["name"].lower().split(" (")[0] for d in rows)

def refine_literal(raw,p):
    # Never correct a restriction or pass inferred text to a write action.
    if re.search(r"\b(?:in|near|around|to) (?:delhi|mumbai|pune|bengaluru|bangalore|chennai|hyderabad)\b",raw):
        return "Search uses your saved city. Check or change your profile city, then repeat without a city."
    if len(set(re.findall(r"\b(\d+)\s*min",raw)))>1:
        return "Which single delivery limit in minutes should I use?"
    if p.restaurant_q or (p.clarify and "cannot verify" in p.clarify): return
    phrase=re.split(r"\b(?:under|up to|below|budget|within|less than|at most|for|no|without|avoid|exclude|from|allergic to)\b",raw)[0].strip(" .!,?")
    phrase=re.sub(r"^(?:(?:find|show|get|me|please|order|can|could|i|would|like|want|need|bring|a|an|some|spicy|vegetarian|nonveg|jain|one|two|three|four|five|six|\d+) +)+","",phrase).strip()
    if not phrase: return
    try: index=menu()
    except (ImportError,OSError,ValueError):
        return "Menu index unavailable. Check the verified catalogue before searching."
    hits=index.exact(phrase)
    if not hits and phrase.endswith("s") and phrase[:-1] in index.vectors:
        hits=[phrase[:-1]]
    if phrase.startswith("veg ") and not hits:
        phrase=phrase[4:]
    if not hits and p.q and phrase in (p.q,p.q+"s"): return
    if len(hits)>1: return "Choose one dish or use the group meal planner."
    if hits:
        p.clarify=""
        p.q=hits[0]
        if p.q.startswith("egg ") and p.diet=="any": p.diet="egg"
        return
    if re.fullmatch(r"egg(?:s| dishes| meals| food)?",phrase):
        if p.diet!="any" or "egg" in p.exclude: return "Please clarify your egg and diet preferences."
        p.clarify=""
        p.diet="egg"
        return
    if p.cuisine or phrase in ("meal","meals","food","something","dishes","options","dinner","light lunch","lunch","breakfast","something spicy","spicy","veg","jain","vegetarian","non veg","non-veg","non veg food","non-veg food"): return
    if re.fullmatch(r"[a-z][a-z -]{2,55}",phrase):
        suggestion=index.suggest(phrase)
        if suggestion and suggestion!=p.q:
            return f"Did you mean {suggestion}? Repeat the full request with your limits. Nothing selected."
        if not p.q and not p.clarify and re.match(r"^(?:find|show|get me|order|i want) ",raw) and not re.search(r"\b(?:meal|food|dishes|options|something|anything|free|allergy|vegetarian|veg|jain|spicy|teekha)\b",phrase):
            return "Which catalogue dish do you mean? Repeat the dish and limits, or ask for a general meal."
