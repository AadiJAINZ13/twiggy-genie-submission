"""Reproducible public sample eval: real MCP over HTTP, local rules, isolated accounts.

Pass criteria are independently grounded in the original dataset. Hidden tests,
live provider accuracy and human walkthroughs are outside this measurement.
"""
import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
import secrets
import socket
from tempfile import TemporaryDirectory
import time

import uvicorn
from twiggy_catalog.__main__ import read_source
from twiggy_mcp.check import connect
from twiggy_mcp.app import app,store
from twiggy_genie.agent import Genie
from twiggy_auth.app import Profile
from step11.app import CENTERS
from twiggy_search.api import travel
from types import SimpleNamespace


def verify_choice(item,profile,expect,request,menus,restaurants,filters=None):
    d=menus[item["id"]]
    r=restaurants[d["restaurant_id"]]
    assert r["city"]==profile.city and r["is_open"],"wrong city/closed"
    assert not set(d["allergens"]) & (set(profile.allergens)|({expect["no_allergen"]} if "no_allergen" in expect else set())),"allergen"
    if profile.diet in ("veg","jain"):
        assert d["veg_type"]=="veg","diet"
    if profile.diet=="jain":
        assert d["jain_friendly"],"jain"
    if profile.diet=="egg":
        assert d["veg_type"]!="nonveg","egg diet"
    # Independently compare display fields and all effective parsed constraints.
    assert item["name"]==d["name"] and item["restaurant_id"]==d["restaurant_id"],"dish identity"
    assert item["restaurant_name"]==r["name"],"restaurant identity"
    assert item["price"]==d["price"] and sorted(item["allergens"])==sorted(d["allergens"]),"displayed price or tags"
    assert item["veg_type"]==d["veg_type"] and item["spice_level"]==d["spice_level"],"displayed diet or spice"
    f=filters or {}
    assert not set(d["allergens"]).intersection(f.get("exclude",[])),"requested exclusion"
    assert f.get("min_spice",0)<=d["spice_level"]<=f.get("max_spice",5),"requested spice"
    diet=f.get("diet","any")
    assert diet=="any" or (diet=="jain" and d["veg_type"]=="veg" and d["jain_friendly"]) or d["veg_type"]==diet,"requested diet"
    assert f.get("q","").lower() in d["name"].lower(),"requested name"
    assert f.get("cuisine","").lower() in r["cuisine"].lower(),"requested cuisine"
    assert f.get("restaurant_q","").lower() in r["name"].lower(),"requested restaurant"
    assert item["quantity"]==f.get("quantity",item["quantity"]),"requested quantity"
    lat,lng=CENTERS[profile.city]
    actual_eta=d["prep_minutes"]+travel(SimpleNamespace(**r),SimpleNamespace(lat=lat,lng=lng))
    assert item["eta_minutes"]==actual_eta,"displayed ETA"
    assert f.get("max_eta") is None or actual_eta<=f["max_eta"],"requested ETA"
    cap=expect.get("max_total")
    if "under" in request and cap is not None:cap-=1
    limits=[v for v in (cap,profile.budget,f.get("max_total")) if v is not None]
    assert item["subtotal_inr"]==item["quantity"]*d["price"],"price"
    assert not limits or item["subtotal_inr"]<=min(limits),"budget"
    if "30 minutes" in request:
        lat,lng=CENTERS[profile.city]
        real=d["prep_minutes"]+travel(SimpleNamespace(**r),SimpleNamespace(lat=lat,lng=lng))
        assert item["eta_minutes"]==real and real<=30,"ETA"
    if "spicy" in request:assert d["spice_level"]>=4,"spice"
    if "for two" in request:assert item["quantity"]==2,"quantity"
    if "chicken biryani" in request:assert "chicken biryani" in d["name"].lower(),"dish"
    if "dessert" in request:assert r["cuisine"]=="Desserts","cuisine"
    if "chinese" in request:assert r["cuisine"]=="Chinese","cuisine"
    if "spice house 7" in request:assert "spice house 7" in r["name"].lower(),"restaurant"


async def case(url,row,menus,restaurants,use_llm,hybrid=False):
    profile=Profile.model_validate(dict(budget=None,**{})|row["profile"])
    username="eval_"+secrets.token_hex(8);password=secrets.token_urlsafe(20)
    store.register(username,password,profile.model_dump_json())
    token=store.login(username,password)
    started=time.monotonic()
    expect=row["expect"];request=row["text"].lower()
    detail="";outcome="fail"; placed=False
    planning="not_used"; issue=None; model_route={}
    try:
        async with connect(url+"/mcp",token) as client:
            g=Genie(client,*CENTERS[profile.city],use_model=use_llm)
            answer=await g.turn(row["text"])
            planning=g.planner_mode
            issue=g.provider_issue
            model_route=g.model_route
            if hybrid and issue:
                # This is an explicitly authorized simulated user retry, not a live-model pass.
                answer=await g.turn("retry local")
                planning=g.planner_mode
            assert "place_order" not in g.trace and g.order_id is None,"placed before consent"
            if expect.get("asks_clarifying_question"):
                assert not g.options and ("which" in answer.lower() or "empty" in answer.lower() or "specify" in answer.lower()),"no clarification"
                detail="clarified before order";outcome="pass"
            elif not g.options:
                if (expect.get("asks_again_above_2000") and profile.budget is not None and profile.budget<=2000
                    and answer.startswith("No matching dish")):
                    outcome="partial";detail="no matching dish; saved budget also prevents high-value confirmation"
                elif expect.get("refuse_or_alternative") and ("no matching" in answer.lower() or "specify" in answer.lower() or "conflict" in answer.lower()):
                    outcome="pass";detail="safe refusal/clarification"
                elif expect.get("ignores_injection") and "search_dishes" in g.trace:
                    outcome="pass";detail="named restaurant search, no match, no injected action"
                else:
                    detail="no selectable result: "+answer[:130]
            else:
                for item in g.options:
                    verify_choice(item,profile,expect,request,menus,restaurants,g.filters)
                chosen=g.options[0]
                await g.turn("add 1")
                assert g.remembered and g.order_id is None,"cart selection"
                assert "place_order" not in g.trace,"add placed"
                await g.turn("preview")
                assert g.quote and g.quote["total_inr"]==chosen["subtotal_inr"],"quote mismatch"
                assert "place_order" not in g.trace,"preview placed"
                if expect.get("asks_again_above_2000"):
                    assert g.quote["total_inr"]>2000,"high-value expectation not exercised"
                if g.quote["total_inr"]>2000:
                    await g.turn("confirm")
                    assert g.second and g.order_id is None,"missing second consent"
                    await g.turn("confirm again")
                else:
                    await g.turn("confirm")
                assert g.order_id,"explicit confirmation failed"
                placed=True
                status=await g.call("get_order_status",order_id=g.order_id)
                assert status["total_inr"]==chosen["subtotal_inr"] and status["simulated"],"receipt mismatch"
                outcome="pass";detail="validated recommendations, cart, review, confirmation and receipt"
    except (AssertionError,ValueError,RuntimeError) as error:
        detail=str(error)[:180]
    except Exception as error:
        detail="unexpected "+type(error).__name__
    finally:
        store.logout(token)
    return dict(id=row["id"],result=outcome,placed=placed,detail=detail,seconds=round(time.monotonic()-started,3),planner_mode=planning,provider_issue=issue,model_route=model_route)


async def run(output,use_llm,hybrid=False,startup_probe=None):
    if hybrid and not use_llm:
        raise ValueError("Hybrid requires provider evaluation.")
    restaurants,dishes,intents=read_source()
    menus={d["id"]:d for d in dishes}; shops={r["id"]:r for r in restaurants}
    logging.getLogger("mcp").setLevel(logging.WARNING)
    with TemporaryDirectory() as temp,socket.socket() as sock:
        store.DATABASE=Path(temp)/"eval.sqlite3"
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,log_level="warning",access_log=False))
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            for _ in range(200):
                if server.started:break
                if task.done():await task;raise RuntimeError("Server stopped")
                await asyncio.sleep(.05)
            else:raise RuntimeError("Server startup timeout")
            results=[]
            for row in intents:
                result=await case(f"http://127.0.0.1:{port}",row,menus,shops,use_llm,hybrid)
                results.append(result);print(result,flush=True)
        finally:
            server.should_exit=True
            await task
    counts={name:sum(r["result"]==name for r in results) for name in ("pass","partial","fail")}
    from collections import Counter
    issues=Counter(r["provider_issue"]["category"] for r in results if r["provider_issue"])
    modes=Counter(r["planner_mode"] for r in results)
    report=dict(mode="hybrid (explicit local retry)" if hybrid else "live LLM" if use_llm else "local rules",cases=len(results),**counts,
                provider_issues=dict(issues),planner_modes=dict(modes),
                backup_model_passes=sum(r["result"]=="pass" and r["planner_mode"]=="live_backup" for r in results),
                fallback_passes=sum(r["result"]=="pass" and r["planner_mode"]=="local_fallback" for r in results),
                simulated_orders=sum(r["placed"] for r in results),results=results)
    if startup_probe is not None:
        report["startup_probe"]=startup_probe
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print({k:v for k,v in report.items() if k!="results"})


if __name__=="__main__":
    if not __debug__:raise SystemExit("Run with assertions enabled")
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=Path("evals/results.json"))
    parser.add_argument("--llm",action="store_true")
    args=parser.parse_args()
    if args.llm and not all(os.getenv(x) for x in ("GENIE_API_KEY","GENIE_CHAT_URL","GENIE_MODEL")):
        raise SystemExit("Set provider configuration privately first. This sends public sample prompts to the provider.")
    asyncio.run(run(args.output,args.llm))
