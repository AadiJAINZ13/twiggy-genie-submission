"""Independent source-data availability audit for the unchanged local sample run."""
import argparse
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from twiggy_catalog.__main__ import read_source,prepare,verify
from twiggy_catalog.models import engine_for
from twiggy_search.api import DB,travel
from twiggy_genie.planner import plan_search,Blocked
from twiggy_auth.app import Profile
from step11.app import CENTERS


def counts(plan,profile,dishes,shops):
    """Pure Python stages over source JSON, never query the production search API."""
    stages={}
    rows=[d for d in dishes if shops[d["restaurant_id"]]["city"]==profile.city]
    stages["city"]=len(rows)
    rows=[d for d in rows if shops[d["restaurant_id"]]["is_open"]]
    stages["open"]=len(rows)
    rows=[d for d in rows if plan.q.lower() in d["name"].lower()
          and plan.cuisine.lower() in shops[d["restaurant_id"]]["cuisine"].lower()
          and plan.restaurant_q.lower() in shops[d["restaurant_id"]]["name"].lower()]
    stages["name_cuisine_restaurant"]=len(rows)
    def allowed(d):
        for diet in (profile.diet,plan.diet):
            # Existing profile policy: nonveg/any allows all, egg defaults to egg
            # when unspecified; a requested nonveg/egg is exact.
            if diet in ("veg","jain") and d["veg_type"]!="veg": return False
            if diet=="jain" and not d["jain_friendly"]: return False
        if profile.diet in ("veg","jain") and plan.diet in ("egg","nonveg"): return False
        if profile.diet=="egg" and plan.diet=="nonveg": return False
        if plan.diet in ("egg","nonveg") and d["veg_type"]!=plan.diet: return False
        if profile.diet=="egg" and plan.diet=="any" and d["veg_type"]!="egg": return False
        return True
    rows=[d for d in rows if allowed(d)]
    stages["diet"]=len(rows)
    excluded=set(profile.allergens)|set(plan.exclude)
    rows=[d for d in rows if not excluded.intersection(d["allergens"])]
    stages["allergens"]=len(rows)
    rows=[d for d in rows if plan.min_spice<=d["spice_level"]]
    stages["spice"]=len(rows)
    point=SimpleNamespace(lat=CENTERS[profile.city][0],lng=CENTERS[profile.city][1])
    if plan.max_eta is not None:
        rows=[d for d in rows if d["prep_minutes"]+travel(SimpleNamespace(**shops[d["restaurant_id"]]),point)<=plan.max_eta]
    stages["eta"]=len(rows)
    minimum=min((d["price"]*plan.quantity for d in rows),default=None)
    caps=[v for v in (plan.max_total,profile.budget) if v is not None]
    cap=min(caps) if caps else None
    rows=[d for d in rows if cap is None or d["price"]*plan.quantity<=cap]
    stages["budget"]=len(rows)
    first_empty=next((name for name,total in stages.items() if total==0),None)
    return dict(stages=stages,quantity=plan.quantity,effective_budget=cap,
                cheapest_eligible_before_budget=minimum,first_empty_stage=first_empty,
                eligible_count=len(rows))


async def run(results_path,output):
    r,d,intents=read_source()
    shops={x["id"]:x for x in r}
    # Integrity comparison against source records, including all prices and tags.
    if not DB.is_file():
        raise RuntimeError("Missing verified catalogue. Run python -m twiggy_catalog.")
    engine=engine_for(DB)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("PRAGMA query_only=ON")
            conn.exec_driver_sql("BEGIN")
            verify(conn,prepare(r,d,intents))
    finally:
        engine.dispose()
    report=json.loads(results_path.read_text(encoding="utf-8"))
    if report.get("mode")!="local rules":
        raise ValueError("Use local evaluation results, not live-provider results.")
    results=report["results"]
    by_id={row["id"]:row for row in results}
    if len(results)!=len(by_id) or set(by_id)!={x["id"] for x in intents}:
        raise ValueError("Evaluation result IDs do not match source sample.")
    for key in ("pass","partial","fail"):
        if report.get(key)!=sum(x["result"]==key for x in results):
            raise ValueError("Evaluation summary inconsistent.")
    diagnostics=[]
    for row in intents:
        result=by_id[row["id"]]
        if result["result"]=="pass": continue
        profile=Profile.model_validate({"budget":None,**row["profile"]})
        diag={"id":row["id"],"result":result["result"],"placed":result["placed"]}
        try:
            plan=await plan_search(row["text"])
        except Blocked:
            diag["diagnosis"]="planner blocked; no independent availability claim"
        else:
            diag.update(counts(plan,profile,d,shops))
            diag["literal_dish"]=plan.q
            diag["cuisine"]=plan.cuisine
            diag["diagnosis"]="no source matches for parsed filters" if diag["eligible_count"]==0 else "eligible source rows exist; investigate application"
            if row["expect"].get("asks_again_above_2000") and profile.budget is not None and profile.budget<=2000:
                diag["expectation_conflict"]="saved budget cannot permit a total above 2000"
        diagnostics.append(diag)
    result={"source_integrity":"verified","mode":"local rules",
            "cases":len(results),"pass":report["pass"],"partial":report["partial"],"fail":report["fail"],
            "full_pass_rate":round(100*report["pass"]/len(results),2),"diagnostics":diagnostics,
            "notice":"Availability uses parsed filters over original source; not an official score. No user constraints were relaxed."}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))
    print("ACCURACY_AUDIT_OK")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--results",type=Path,default=Path("evals/results.json"))
    parser.add_argument("--output",type=Path,default=Path("evals/accuracy_audit.json"))
    args=parser.parse_args()
    asyncio.run(run(args.results,args.output))
