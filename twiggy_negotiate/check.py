"""Real MCP scope and counterfactual verification against source data."""
import asyncio
import secrets
from types import SimpleNamespace
from unittest.mock import patch
from twiggy_auth.app import Profile
from twiggy_auth import store
from twiggy_catalog.__main__ import read_source
from twiggy_genie.agent import Genie
from twiggy_mcp import check
from twiggy_mcp.check import connect,tool
from twiggy_search.api import travel

async def exercise(url):
    restaurants,dishes,_=read_source()
    shops={r["id"]:r for r in restaurants}
    point=dict(lat=12.9716,lng=77.5946)
    def account(city,budget):
        profile=Profile(city=city,diet="veg",budget=budget,allergens=["peanut"])
        name="nego_"+secrets.token_hex(6);password=secrets.token_urlsafe(24)
        store.register(name,password,profile.model_dump_json())
        return store.login(name,password)
    def eligible(city,budget,quantity=1):
        return [(d["price"]*quantity,d["prep_minutes"]+travel(SimpleNamespace(**shops[d["restaurant_id"]]),SimpleNamespace(**point)))
                for d in dishes if shops[d["restaurant_id"]]["city"]==city and shops[d["restaurant_id"]]["is_open"]
                and d["veg_type"]=="veg" and "peanut" not in d["allergens"] and d["price"]*quantity<=budget]
    rows=eligible("Bengaluru",275)
    mincost=min(c for c,t in rows)
    mineta=min(t for c,t in rows)
    async with connect(url+"/mcp",account("Bengaluru",275)) as a,connect(url+"/mcp",account("Pune",1)) as b:
        paired=Genie(a,**point)
        await paired.turn("veg up to 1 within 1 minute no peanut")
        original=paired.filters.copy()
        answer=await paired.turn("negotiate")
        assert "accept both" in answer and paired.filters==original,answer
        choices=paired.pair_offer[1]
        for c,t in choices:
            assert (c,t) in rows and not any(x<=c and y<=t and (x,y)!=(c,t) for x,y in rows)
        cmd="accept both %d %d"%choices[0]
        await paired.turn("cart")
        assert "No current" in await paired.turn(cmd)
        await paired.turn("negotiate")
        assert "No current" in await paired.turn("accept both 999999 999")
        await paired.turn("negotiate")
        await paired.turn(cmd)
        assert paired.options and paired.filters=={**original,"max_total":choices[0][0],"max_eta":choices[0][1]}
        assert not (await tool(a,"get_cart"))["items"]
        print("JOINT_CONSENT_MCP_OK")
        result=await tool(a,"negotiation_options",diet="veg",max_total=1,**point)
        assert result["baseline_count"]==0
        assert result["proposals"]==[dict(field="max_total",current=1,proposed=mincost,matches_at_minimum=sum(c==mincost for c,t in rows),unit="INR")]
        eta=await tool(a,"negotiation_options",diet="veg",max_total=275,max_eta=1,**point)
        assert eta["baseline_count"]==0 and len(eta["proposals"])==1
        assert eta["proposals"][0]["field"]=="max_eta" and eta["proposals"][0]["proposed"]==mineta
        assert not (await tool(a,"negotiation_options",max_total=1,max_eta=1,**point))["proposals"]
        assert (await tool(a,"negotiation_options",max_total=275,**point))["baseline_count"]==len(rows)
        assert not (await tool(b,"negotiation_options",max_total=1,**point))["proposals"]
        for extra in ({"diet":"nonveg"},{"user_id":"foreign"},{"exclude":["sesame"]},{"max_total":"1"}):
            await tool(a,"negotiation_options",True,**{**point,"max_total":1,**extra})
        assert not (await tool(a,"get_cart"))["items"]
        g=Genie(a,**point)
        await g.turn("veg under 2 no peanut")
        before=g.filters.copy()
        assert f"accept budget {mincost}" in await g.turn("negotiate")
        assert g.filters==before and not g.options and not g.order_id
        await g.turn("cart")
        assert "No current" in await g.turn(f"accept budget {mincost}")
        await g.turn("negotiate")
        await g.turn(f"accept budget {mincost}")
        assert g.options and g.filters=={**before,"max_total":mincost}
        assert all(r["subtotal_inr"]<=mincost for r in g.options)
        assert not (await tool(a,"get_cart"))["items"] and not (await tool(b,"get_cart"))["items"]
        await g.turn("add 1");await g.turn("preview")
        assert g.quote and not g.order_id
        await g.turn("confirm");assert g.order_id
        print("PASS: exact independent budget/ETA counterfactuals, profile cap, no silent relaxation, stale approval and explicit checkout")

if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("NEGOTIATION_CHECK_OK")
