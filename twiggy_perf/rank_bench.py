"""Bounded in-process ranking benchmark on synthetic and original catalogue rows.

No external traffic, HTTP, database, provider usage or actual user activity.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from math import ceil
from time import perf_counter_ns, perf_counter
import json
from pathlib import Path
from twiggy_cache.bench import dataset, SHA
from twiggy_pareto.rank import efficient_vectors, pareto
from twiggy_graph.graph import graph_rank
from .rank_reference import brute_frontier,eager_graph_rank

ROOT=Path(__file__).resolve().parents[1]


def stats(values):
    ordered=sorted(values)
    return {"median_ms":round(median(ordered),3),
            "p95_ms":round(ordered[ceil(.95*len(ordered))-1],3)}


def timed(fn):
    start=perf_counter_ns()
    result=fn()
    return result,(perf_counter_ns()-start)/1e6


def compare(old,new,rounds):
    expected=old()
    if new()!=expected:
        raise RuntimeError("Warm-up rank parity mismatch")
    baseline=[];optimized=[]
    for i in range(rounds):
        order=((old,baseline),(new,optimized)) if i%2==0 else ((new,optimized),(old,baseline))
        for fn,series in order:
            result,ms=timed(fn)
            if result!=expected:
                raise RuntimeError("Timed rank parity mismatch")
            series.append(ms)
    return {"baseline":stats(baseline),"optimized":stats(optimized),
            "median_ratio":round(median(baseline)/median(optimized),2)}


def run(rounds=3):
    groups=dataset()
    cases={}
    for size in (100,500,1000):
        vectors=[(i,size-i,-4) for i in range(size)]
        cases[f"frontier_all_nondominated_{size}"]=compare(
            lambda:brute_frontier(vectors),lambda:efficient_vectors(vectors),rounds)
    rows=[r for rs in groups.values() for r in rs]
    # Use a fixed synthetic 10-minute travel component, not user coordinates or an API ETA.
    vectors=[(r["price"],r["prep_minutes"]+10,-r["rating"]) for r in rows[:1000]]
    cases["frontier_catalogue_1000"]=compare(lambda:brute_frontier(vectors),
                                             lambda:efficient_vectors(vectors),rounds)
    graph_jobs=[(rows,term) for _,rows in sorted(groups.items()) for term in ("nashta","rice","snack")]
    def old_graph():
        return [eager_graph_rank(rows,term) for rows,term in graph_jobs]
    def new_graph():
        return [graph_rank(rows,term) for rows,term in graph_jobs]
    cases["graph_catalogue_18_queries"]=compare(old_graph,new_graph,rounds)
    # Bounded mixed read-only workload across 4 local threads. Separate input
    # batches; no network or server target. Exact responses verified per job.
    jobs=[]
    for rows,term in graph_jobs:
        jobs.append(("graph",rows,term))
    for rows in groups.values():
        fixtures=[{**r,"eta_minutes":r["prep_minutes"]+10} for r in rows]
        jobs.append(("pareto",fixtures,None))
    jobs*=2
    def execute(job):
        kind,rows,term=job
        return graph_rank(rows,term) if kind=="graph" else pareto(rows)
    expected=[execute(job) for job in jobs]
    def measured(job):
        return timed(lambda:execute(job))
    start=perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(measured,jobs))
    duration=perf_counter()-start
    if [v for v,_ in results]!=expected:
        raise RuntimeError("Concurrent ranking parity mismatch")
    report={"source_sha256":SHA,"rounds":rounds,"parity":True,
            "comparisons":cases,"bounded_mixed_workload":{"workers":4,"completed":len(jobs),
            "parity":True,"wall_seconds":round(duration,3),"jobs_per_second":round(len(jobs)/duration,2),
            "per_job":stats([ms for _,ms in results])},
            "notice":"Local in-process ranking only; not HTTP throughput or a live load test. Timings are machine-specific. Synthetic travel component is ten minutes."}
    (ROOT/"evals"/"rank_benchmark_local.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print(json.dumps(report,indent=2))
    print("RANK_SCALE_BENCHMARK_OK")
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rounds",type=int,choices=range(1,6),default=3)
    run(p.parse_args().rounds)
