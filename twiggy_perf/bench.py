"""Reproducible catalogue benchmark; no LLM, network or real user activity."""
import argparse
import json
from math import ceil
from statistics import median
from time import perf_counter_ns
from sqlalchemy import select
from sqlalchemy.orm import Session
from twiggy_catalog.models import Dish, Restaurant
from twiggy_search.api import DB, engine, Filters, matches
from .reference import reference_matches


def scenarios():
    point={"lat":12.9716,"lng":77.5946}
    cases=[
        ("broad Bengaluru","Bengaluru",{}),
        ("diet","Bengaluru",{"diet":"veg"}),
        ("strict","Bengaluru",{"diet":"veg","exclude":["peanut","dairy"],"max_total":299,"min_spice":4,"max_eta":30,**point}),
        ("quantity","Bengaluru",{"quantity":3,"max_total":750,"diet":"veg"}),
        ("jain","Mumbai",{"diet":"jain","exclude":["gluten","soy"]}),
        ("literal","Delhi",{"q":"biryani","diet":"nonveg","quantity":2}),
        ("named restaurant","Bengaluru",{"restaurant_q":"Sweet Corner","max_total":300}),
        ("cuisine","Pune",{"cuisine":"Chinese","diet":"veg"}),
        ("escaped wildcard","Bengaluru",{"q":"%"}),
        ("zero budget","Hyderabad",{"max_total":0}),
        ("delivery only","Bengaluru",{"max_eta":40,**point}),
        ("all tags excluded","Chennai",{"exclude":["egg","dairy","peanut","soy","tree_nut","shellfish","gluten"]}),
    ]
    for name,city,params in cases:
        yield name, select(Dish,Restaurant).join(Restaurant).where(
            Restaurant.city==city,Restaurant.is_open.is_(True)),Filters(**params)


def timed(fn,query,filters):
    with Session(engine) as db:
        db.connection().exec_driver_sql("PRAGMA query_only=ON")
        start=perf_counter_ns()
        rows=fn(db,query,filters)
        return rows,(perf_counter_ns()-start)/1e6


def stats(values):
    values=sorted(values)
    return {"median_ms":round(median(values),3),"p95_ms":round(values[ceil(.95*len(values))-1],3)}


def run(rounds=5):
    if not DB.is_file():
        raise RuntimeError("Missing verified catalogue. Run python -m twiggy_catalog first.")
    old_times,new_times=[],[]
    summary=[]
    for name,query,filters in scenarios():
        expected,_=timed(reference_matches,query,filters)
        actual,_=timed(matches,query,filters)
        if actual!=expected:
            raise RuntimeError("Result mismatch: "+name)
        old,new=[],[]
        for n in range(rounds):
            order=[reference_matches,matches] if n%2==0 else [matches,reference_matches]
            for fn in order:
                rows,ms=timed(fn,query,filters)
                if rows!=expected:
                    raise RuntimeError("Result changed during benchmark: "+name)
                (old if fn is reference_matches else new).append(ms)
        summary.append({"scenario":name,"matches":len(expected),"baseline":stats(old),"optimized":stats(new)})
        old_times.extend(old);new_times.extend(new)
    result={"mode":"local catalogue query only; warmed and interleaved",
            "scenarios":len(summary),"rounds":rounds,"parity":True,
            "baseline":stats(old_times),"optimized":stats(new_times),"details":summary}
    print(json.dumps(result,indent=2))
    print("PERFORMANCE_CHECK_OK")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--rounds",type=int,choices=range(1,31),default=5)
    run(parser.parse_args().rounds)
