"""Real authenticated MCP, independent frontier oracle and commerce flow."""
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
        name="pareto_"+secrets.token_hex(6);password=secrets.token_urlsafe(24)
        store.register(name,password,profile.model_dump_json())
        return store.login(name,password)
    def eligible(city,quantity,max_total,max_eta,exclude):
        out={}
        for d in dishes:
            r=shops[d["restaurant_id"]]
            if r["city"]!=city or not r["is_open"] or d["veg_type"]!="veg" or set(d["allergens"])&set(exclude):
                continue
            cost=d["price"]*quantity
            eta=d["prep_minutes"]+travel(SimpleNamespace(**r),SimpleNamespace(**point))
            if cost<=max_total and (max_eta is None or eta<=max_eta):
                out[d["id"]]=(cost,eta,d["rating"])
        return out
    def frontier(rows):
        return {id for id,(c,t,r) in rows.items() if not any(c2<=c and t2<=t and r2>=r and (c2<c or t2<t or r2>r) for c2,t2,r2 in rows.values())}
    async with connect(url+"/mcp",account("Bengaluru")) as a,connect(url+"/mcp",account("Pune")) as b:
        params=dict(diet="veg",max_total=299,max_eta=30,exclude=["dairy"],quantity=1,limit=20,**point)
        available=eligible("Bengaluru",1,275,30,["peanut","dairy"])
        expected=frontier(available)
        result=await tool(a,"pareto_search",**params)
        assert expected and result["items"]
        assert result["eligible_total"]==len(available) and result["total"]==len(expected)
        assert result["dominated_total"]==len(available)-len(expected)
        assert len(result["items"])==min(20,len(expected))
        for r in result["items"]:
            assert r["id"] in expected
            assert (r["subtotal_inr"],r["eta_minutes"],r["rating"])==available[r["id"]]
        for extra in ({"diet":"nonveg"},{"user_id":"foreign"},{"exclude":["sesame"]},{"lat":None},{"max_total":"299"}):
            await tool(a,"pareto_search",True,**{**params,**extra})
        assert not (await tool(a,"pareto_search",**{**params,"max_total":1}))["items"]
        two=await tool(a,"pareto_search",**{**params,"quantity":2})
        expected_two=frontier(eligible("Bengaluru",2,275,30,["peanut","dairy"]))
        assert two["total"]==len(expected_two) and all(r["id"] in expected_two and r["quantity"]==2 for r in two["items"])
        foreign=await tool(b,"pareto_search",**point)
        assert all(r["id"] in frontier(eligible("Pune",1,275,None,["peanut"])) for r in foreign["items"])
        assert not (await tool(a,"get_cart"))["items"] and not (await tool(b,"get_cart"))["items"]
        g=Genie(a,**point)
        assert "non-dominated" in await g.turn("pareto | veg | under 300 | no peanut | within 30 minutes")
        assert g.options and g.trace==["pareto_search"] and not g.order_id
        await g.turn("no dairy")
        assert g.trace==["pareto_search"] and g.filters["exclude"]==["dairy","peanut"]
        await g.turn("new search")
        assert "Which dish" in await g.turn("add 1")
        await g.turn("pareto | veg | under 300 | no peanut | within 30 minutes")
        await g.turn("add 1");await g.turn("preview")
        assert g.quote and not g.order_id
        await g.turn("confirm");assert g.order_id
        assert not (await tool(b,"get_cart"))["items"]
        print("PASS: independent exact Pareto frontier, quantity, profile filters, isolation, explicit consent")

if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("PARETO_CHECK_OK")
