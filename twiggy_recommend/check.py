"""Real local MCP, cold start, per-user history isolation and current restrictions."""
import asyncio
import secrets
from unittest.mock import patch

import httpx
from twiggy_auth.app import Profile
from twiggy_auth import store
from twiggy_genie.agent import Genie
from twiggy_catalog.__main__ import read_source
from twiggy_mcp import check
from twiggy_mcp.check import connect,tool
from twiggy_search.api import travel
from types import SimpleNamespace


async def exercise(url):
    restaurants,dishes,_=read_source()
    shops={i["id"]:i for i in restaurants}
    menus={i["id"]:i for i in dishes}
    def account():
        p=Profile(city="Bengaluru",diet="veg",budget=600,allergens=["peanut"])
        username,password="reco_"+secrets.token_hex(5),secrets.token_urlsafe(24)
        store.register(username,password,p.model_dump_json())
        return store.login(username,password)
    a,b=account(),account()
    point=dict(lat=12.9716,lng=77.5946)
    params=dict(diet="veg",max_total=299,max_eta=30,exclude=["peanut"],**point)
    async with connect(url+"/mcp",a) as alice,connect(url+"/mcp",b) as bob:
        cold=await tool(alice,"recommend_dishes",use_history=True,**params)
        assert cold["mode"]=="rating_cold_start" and cold["history_orders"]==0 and cold["items"]
        # Rating-only mode must not touch history, even when it exists.
        with patch("twiggy_recommend.api.user_history",side_effect=AssertionError("history must not be read")):
            rated=await tool(alice,"recommend_dishes",**params)
            assert rated["mode"]=="rating_only" and rated["history_orders"]==0
        assert not (await tool(alice,"get_cart"))["items"]
        g=Genie(alice,**point)
        await g.turn("spicy veg under 300 within 30 minutes no peanut")
        index=next(i for i,x in enumerate(g.options,1) if "dairy" in x["allergens"])
        await g.turn("add "+str(index))
        await g.turn("preview")
        assert g.quote and not g.order_id
        await g.turn("confirm")
        assert g.order_id
        personal=await tool(alice,"recommend_dishes",use_history=True,**params)
        assert personal["mode"]=="personalized" and personal["history_orders"]==1 and personal["items"]
        assert "Previously ordered dish type" in personal["items"][0]["recommendation_reasons"]
        other=await tool(bob,"recommend_dishes",use_history=True,**params)
        assert other["mode"]=="rating_cold_start" and other["history_orders"]==0
        await tool(bob,"recommend_dishes",True,use_history=True,user_id="alice",**params)
        await tool(alice,"recommend_dishes",True,use_history="true",**params)
        await tool(alice,"recommend_dishes",True,use_history=True,**{**params,"diet":"nonveg"})
        assert not (await tool(alice,"recommend_dishes",use_history=True,**{**params,"max_total":1}))["items"]
        assert not (await tool(alice,"get_cart"))["items"]
        print("PASS: rating-only isolation, cold start, per-user history, repeat-dish ranking and typed rejects")
        print("Personalized top:", personal["items"][0]["name"],personal["items"][0]["recommendation_reasons"])
    async with httpx.AsyncClient(base_url=url,trust_env=False,headers={"Authorization":"Bearer "+a}) as http:
        profile=Profile(city="Bengaluru",diet="veg",budget=275,allergens=["peanut","dairy"])
        (await http.put("/me/profile",json=profile.model_dump())).raise_for_status()
    async with connect(url+"/mcp",a) as alice:
        current=await tool(alice,"recommend_dishes",use_history=True,**params)
        assert current["history_orders"]==1 and current["items"]
        for row in current["items"]:
            d=menus[row["id"]];r=shops[d["restaurant_id"]]
            assert r["city"]=="Bengaluru" and r["is_open"] and d["veg_type"]=="veg"
            assert not {"dairy","peanut"}.intersection(d["allergens"])
            assert row["subtotal_inr"]==d["price"]<=275
            eta=d["prep_minutes"]+travel(SimpleNamespace(**r),SimpleNamespace(**point))
            assert row["eta_minutes"]==eta<=30
            assert "description" not in row and "order_id" not in row
        g=Genie(alice,**point)
        await g.turn("recommend | veg | under 300 | no peanut")
        assert g.options and "recommend_dishes" in g.trace
        assert "only" in await g.turn("save search")
        await g.turn("within 30 minutes, no dairy")
        assert g.options and "recommend_dishes" in g.trace
        assert "new search first" in await g.turn("recommend rated")
        assert not g.options
        assert "Which dish" in await g.turn("add 1")
        assert not (await tool(alice,"get_cart"))["items"]
        await g.turn("new search")
        await g.turn("recommend rated | veg | under 300 | within 30 minutes")
        assert g.options and g.recommend_mode is False
        await g.turn("add 1")
        await g.turn("preview")
        assert g.quote and not g.order_id
        await g.turn("cancel")
        assert "Preview first" in await g.turn("confirm")
        await g.turn("preview")
        await g.turn("confirm")
        assert g.order_id
        print("PASS: changed profile, authoritative price/ETA/diet/allergens, stale options and explicit confirmation")


if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("RECOMMEND_CHECK_OK")
