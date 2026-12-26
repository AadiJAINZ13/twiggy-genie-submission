"""Step 57 ranking reference functions for independent parity verification."""
from collections import defaultdict, deque
from dataclasses import dataclass
from twiggy_semantic.rank import SAFE_FIELDS, query_tokens, catalogue_features

MAX_ROWS=1000
MAX_DEPTH=3
MAX_VISITS=6000

@dataclass(frozen=True, order=True)
class Node:
    kind: str
    key: str

@dataclass(frozen=True, order=True)
class Edge:
    target: Node
    relation: str
    provenance: str

class ReferenceGraph:
    def __init__(self,rows):
        self.adjacency=defaultdict(set)
        self.labels={}
        self.rows={}
        if len(rows)>MAX_ROWS:
            raise ValueError("Too many eligible graph rows; narrow your search.")
        for row in sorted(rows,key=lambda r:r["id"]):
            did=row["id"]
            if did in self.rows:
                raise ValueError("Duplicate catalogue IDs")
            self.rows[did]=row
            dish=self.node("dish",did,row["name"])
            restaurant=self.node("restaurant",row["restaurant_id"],row["restaurant_name"])
            cuisine=self.node("cuisine",row["cuisine"].casefold(),row["cuisine"])
            diet=self.node("diet",row["veg_type"])
            features=catalogue_features(row["name"],row["cuisine"])
            name_text=features.name_text
            name=self.node("name",name_text)
            self.link(name,dish,"names_dish","catalogue:Dish.name (normalized)")
            self.link(restaurant,dish,"serves","catalogue:Dish.restaurant_id")
            self.link(cuisine,restaurant,"classifies","catalogue:Restaurant.cuisine")
            self.link(dish,diet,"has_diet_tag","catalogue:Dish.veg_type")
            for tag in sorted(row["allergens"]):
                self.link(dish,self.node("allergen_tag",tag),"has_allergen_tag","catalogue:DishAllergen.allergen")
            if row["jain_friendly"]:
                self.link(dish,self.node("diet","jain"),"has_jain_tag","catalogue:Dish.jain_friendly")
            for term,normalized in features.name_terms:
                self.link(self.node("term",normalized),name,"matches_name_term",
                          "derived:normalized name token" if normalized==term else "curated:query alias")
            for term,normalized in features.cuisine_terms:
                self.link(self.node("term",normalized),cuisine,"matches_cuisine_term",
                          "derived:normalized cuisine token" if normalized==term else "curated:query alias")
            # Match curated phrases to dish names, not restaurant descriptions.
            for concept in features.name_concepts:
                self.link(self.node("concept",concept),name,"related_name","curated:food concept")
    def node(self,kind,key,label=None):
        node=Node(kind,key)
        self.labels.setdefault(node,label if label is not None else key)
        self.adjacency.setdefault(node,set())
        return node
    def link(self,start,end,relation,provenance):
        self.adjacency[start].add(Edge(end,relation,provenance))
    def describe(self,node):
        return dict(kind=node.kind,id=node.key,label=self.labels[node])
    def paths(self,term):
        seeds=[Node(k,term) for k in ("term","concept") if Node(k,term) in self.labels]
        queue=deque((s,()) for s in seeds)
        seen=set(seeds)
        hits={}
        visits=0
        while queue:
            node,path=queue.popleft()
            visits+=1
            if visits>MAX_VISITS:
                raise ValueError("Graph traversal limit exceeded; narrow your search.")
            if node.kind=="dish":
                hits[node.key]=path
                continue
            if len(path)>=MAX_DEPTH:
                continue
            for edge in sorted(self.adjacency[node],key=lambda e:(e.relation,e.target,e.provenance)):
                if edge.target in seen:
                    continue
                seen.add(edge.target)
                queue.append((edge.target,path+((node,edge),)))
        return hits,visits
    def explain(self,path):
        return [dict(source=self.describe(start),relation=edge.relation,
                     target=self.describe(edge.target),provenance=edge.provenance)
                for start,edge in path]




def brute_frontier(vectors):
    unique=set(vectors)
    return {v for v in unique if not any(
        other != v and other[0]<=v[0] and other[1]<=v[1] and other[2]<=v[2]
        for other in unique)}


def eager_graph_rank(rows,phrase,limit=10):
    terms=query_tokens(phrase)
    graph=ReferenceGraph(rows)
    per_term=[]
    visits=0
    for term in terms:
        paths,count=graph.paths(term)
        per_term.append(paths)
        visits+=count
    ids=set.intersection(*(set(paths) for paths in per_term))
    found=[]
    for did in sorted(ids):
        row=graph.rows[did]
        paths=[p[did] for p in per_term]
        hops=sum(len(p) for p in paths)
        inferred=sum(edge.provenance.startswith("curated:") for p in paths for _,edge in p)
        evidence=[dict(term=term,edges=graph.explain(path)) for term,path in zip(terms,paths)]
        result={k:row[k] for k in SAFE_FIELDS if k in row}
        result.update(graph_paths=evidence,graph_hops=hops,curated_edges=inferred,
                      match_kind="graph relation path")
        found.append(result)
    found.sort(key=lambda r:(r["graph_hops"],r["curated_edges"],-r["rating"],r["subtotal_inr"],
                             r["eta_minutes"] if r["eta_minutes"] is not None else 10**9,r["id"]))
    return dict(total=len(found),items=found[:limit],graph=dict(nodes=len(graph.labels),
           edges=sum(map(len,graph.adjacency.values())),visited=visits,max_depth=MAX_DEPTH))
