"""Interleaved, offline parity and timing on original catalogue label data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from unittest.mock import patch
from zipfile import ZipFile
from twiggy_semantic.rank import FEATURE_CACHE, catalogue_features, hybrid_rank
from twiggy_graph.graph import graph_rank

SHA="c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f"
ROOT=Path(__file__).resolve().parents[1]


def dataset():
    p=next((ROOT/"data").glob("*twiggy_genie_v1*.zip"))
    if hashlib.sha256(p.read_bytes()).hexdigest()!=SHA:
        raise ValueError("Original catalogue archive mismatch")
    with ZipFile(p) as z:
        def load(name):
            return json.loads(z.read(f"twiggy_genie_v1/{name}.json"))
        restaurants={r["id"]:r for r in load("restaurants")}
        dishes=load("dishes")
    groups={}
    for dish in dishes:
        r=restaurants[dish["restaurant_id"]]
        if r["is_open"]:
            row={**dish,"restaurant_name":r["name"],"cuisine":r["cuisine"],"quantity":1,
                 "subtotal_inr":dish["price"],"eta_minutes":None}
            # Keep only fields used for in-memory evaluation, never private descriptions.
            row.pop("description",None)
            groups.setdefault(r["city"],[]).append(row)
    return groups


def timed(fn, enabled):
    with patch.dict(os.environ,{"TWIGGY_DISABLE_FEATURE_CACHE":"0" if enabled else "1"}):
        start=perf_counter_ns()
        result=fn()
        return result,(perf_counter_ns()-start)/1e6


def run(rounds=5):
    groups=dataset()
    rows=[r for group in groups.values() for r in group]
    pairs=[(r["name"],r["cuisine"]) for r in rows]
    def labels():
        return [catalogue_features(*p) for p in pairs]
    def rank():
        return [(city,kind,fn(group,term)) for city,group in sorted(groups.items())
                for kind,fn in (("semantic",hybrid_rank),("graph",graph_rank))
                for term in ("nashta","snack","rice")]
    FEATURE_CACHE.clear()
    measurements={}
    for name,fn in (("label_features",labels),("in_memory_rank",rank)):
        expected,_=timed(fn,False)
        warmed,_=timed(fn,True)
        if warmed!=expected:
            raise RuntimeError("Warm-cache parity failure: "+name)
        cold=[];warm=[]
        for i in range(rounds):
            for enabled in ([False,True] if i%2==0 else [True,False]):
                observed,ms=timed(fn,enabled)
                if observed!=expected:
                    raise RuntimeError("Repeated parity failure: "+name)
                (warm if enabled else cold).append(ms)
        measurements[name]={"uncached_median_ms":round(median(cold),3),
            "warm_cache_median_ms":round(median(warm),3),
            "ratio_uncached_to_warm":round(median(cold)/median(warm),2)}
    result={"source_sha256":SHA,"open_catalogue_rows":len(rows),"unique_label_pairs":len(set(pairs)),
            "cities":len(groups),"rank_queries_per_round":len(groups)*2*3,"rounds":rounds,
            "parity":True,"measurements":measurements,"cache_counters":FEATURE_CACHE.stats(),
            "notice":"In-memory ranking and feature timing on open catalogue rows, no database/auth/network/LLM/checkout. Not API latency or official score."}
    (ROOT/"evals"/"cache_benchmark_local.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))
    print("CACHE_BENCHMARK_OK")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds",type=int,choices=range(1,11),default=5)
    run(parser.parse_args().rounds)
