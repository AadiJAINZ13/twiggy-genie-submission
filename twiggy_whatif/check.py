"""Real loopback MCP checks and independent raw-catalogue oracle."""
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
    def account(city):
        profile=Profile(city=city,diet="veg",budget=275,allergens=["peanut"])
        name="whatif_"+secrets.token_hex(6);password=secrets.token_urlsafe(24)
        store.register(name,password,profile.model_dump_json())
        return store.login(name,password)
    def oracle(city,budget,eta,qty):
        result=[]
        for d in dishes:
            r=shops[d["restaurant_id"]]
            if r["city"]!=city or not r["is_open"] or d["veg_type"]!="veg" or {"peanut","dairy"}&set(d["allergens"]):continue
            cost=d["price"]*qty;t=d["prep_minutes"]+travel(SimpleNamespace(**r),SimpleNamespace(**point))
            if cost<=min(budget,275) and t<=eta:result.append((cost,t,d["rating"]))
        return dict(count=len(result),min_subtotal_inr=min((r[0] for r in result),default=None),
                    min_eta_minutes=min((r[1] for r in result),default=None),max_rating=max((r[2] for r in result),default=None))
    scenarios=[dict(field="max_total",value=500),dict(field="max_eta",value=40),dict(field="quantity",value=2)]
    params=dict(diet="veg",exclude=["dairy"],max_total=200,max_eta=30,quantity=1,scenarios=scenarios,**point)
    async with connect(url+"/mcp",account("Bengaluru")) as a,connect(url+"/mcp",account("Pune")) as b:
        metadata=next(t for t in (await a.list_tools()).tools if t.name=="what_if_compare")
        assert metadata.annotations.readOnlyHint is True and metadata.annotations.openWorldHint is False
        result=await tool(a,"what_if_compare",**params)
        baseline=oracle("Bengaluru",200,30,1)
        assert result["baseline"]==baseline
        for case,expected,effective in zip(result["comparisons"],[oracle("Bengaluru",500,30,1),oracle("Bengaluru",200,40,1),oracle("Bengaluru",200,30,2)],[275,40,2]):
            assert case["metrics"]==expected and case["effective"]==effective and case["count_delta"]==expected["count"]-baseline["count"]
        assert (await tool(b,"what_if_compare",**params))["baseline"]==oracle("Pune",200,30,1)
        for update in ({"user_id":"foreign"},{"diet":"nonveg"},{"scenarios":[dict(field="diet",value=1)]},
                       {"scenarios":[dict(field="quantity",value=0)]},{"scenarios":[scenarios[0],scenarios[0]]},
                       {"scenarios":[dict(field="max_eta",value="40")]}):
            await tool(a,"what_if_compare",True,**{**params,**update})
        assert not (await tool(a,"get_cart"))["items"] and not (await tool(b,"get_cart"))["items"]
        g=Genie(a,**point)
        await g.turn("veg under 300 no peanut within 30 minutes")
        before=g.filters.copy();options=g.options.copy()
        assert options
        assert "not applied" in await g.turn("what if budget 500 | eta 40 | quantity 2")
        assert g.filters==before and g.options==options and g.trace==["get_cart","what_if_compare"]
        assert not (await tool(a,"get_cart"))["items"] and not g.order_id
        await g.turn("add 1");await g.turn("preview")
        assert g.quote and not g.order_id
        assert "Previous quote cancelled" in await g.turn("what if budget 500")
        assert not g.quote and "Preview first" in await g.turn("confirm")
        await g.turn("preview");await g.turn("confirm")
        assert g.order_id and not (await tool(b,"get_cart"))["items"]
        print("PASS: independent scenario oracle, saved profile cap, isolation, no mutation, stale quote guard")

if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("WHATIF_CHECK_OK")
