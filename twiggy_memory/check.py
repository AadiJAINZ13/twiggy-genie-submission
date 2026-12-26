"""Persistence, isolation and consent tests over the real loopback MCP gateway."""
import asyncio
import secrets

import httpx
from twiggy_auth.app import Profile
from twiggy_auth import store
from twiggy_genie.agent import Genie
from twiggy_mcp import check
from twiggy_mcp.check import connect, tool
from unittest.mock import patch


async def exercise(url):
    def account():
        profile=Profile(city="Bengaluru",diet="veg",allergens=["peanut"],budget=600)
        name,password="mem_"+secrets.token_hex(6),secrets.token_urlsafe(24)
        uid=store.register(name,password,profile.model_dump_json())
        return uid,name,password,store.login(name,password)
    uid,name,password,a=account()
    _,_,_,b=account()
    point=dict(lat=12.9716,lng=77.5946)
    async with connect(url+"/mcp",a) as alice,connect(url+"/mcp",b) as bob:
        g=Genie(alice,**point)
        assert (await tool(alice,"get_search_memory"))["filters"] is None
        await g.turn("spicy veg under 300 within 30 minutes no peanuts")
        assert g.options
        assert (await tool(alice,"get_search_memory"))["filters"] is None
        await g.turn("sirf dosa dikhao, within 25 minutes aur no dairy")
        saved=dict(g.filters)
        assert saved["exclude"]==["dairy","peanut"] and saved["max_total"]==299
        assert "Search saved" in await g.turn("save search")
        assert (await tool(alice,"get_search_memory"))["filters"]==saved
        assert (await tool(bob,"get_search_memory"))["filters"] is None
        await tool(bob,"get_search_memory",True,user_id=uid)
        await tool(bob,"save_search_memory",True,filters=saved,user_id=uid)
        await tool(bob,"delete_search_memory",True,user_id=uid)
        await tool(alice,"save_search_memory",True,filters={**saved,"quote_id":"invalid"})
        assert not (await tool(alice,"get_cart"))["items"]
        assert "new search first" in await g.turn("recall search")
        print("PASS: explicit opt-in, atomic multi-clause edit, no raw chat, per-user memory isolation")
    # Real logout and re-login; saved search is account-scoped, not session-scoped.
    async with httpx.AsyncClient(base_url=url,trust_env=False,headers={"Authorization":"Bearer "+a}) as client:
        (await client.post("/auth/logout")).raise_for_status()
        assert (await client.get("/me/search-memory")).status_code==401
    token=store.login(name,password)
    async with httpx.AsyncClient(base_url=url,trust_env=False,headers={"Authorization":"Bearer "+token}) as client:
        profile=Profile(city="Bengaluru",diet="veg",allergens=["peanut"],budget=275)
        (await client.put("/me/profile",json=profile.model_dump())).raise_for_status()
        result=await client.get("/me/search-memory")
        assert result.status_code==200 and result.headers["cache-control"]=="no-store"
    async with connect(url+"/mcp",token) as alice:
        g=Genie(alice,**point)
        assert g.filters=={} and g.quote is None and not g.options
        assert "Preview first" in await g.turn("confirm")
        reply=await g.turn("recall search")
        assert g.filters==saved and "search_dishes" in g.trace
        assert g.options and reply.startswith("Search:")
        assert all(x["subtotal_inr"]<=275 and not set(x["allergens"]) & {"dairy","peanut"} for x in g.options)
        assert not g.order_id and not (await tool(alice,"get_cart"))["items"]
        await g.turn("add 1")
        await g.turn("preview")
        assert g.quote
        await g.turn("forget search")
        assert not g.quote and (await tool(alice,"get_search_memory"))["filters"] is None
        assert "Preview first" in await g.turn("confirm")
        assert not g.order_id and (await tool(alice,"get_cart"))["items"]
        await g.turn("clear")
        assert "No saved search" in await g.turn("recall search")
        assert (await tool(alice,"delete_search_memory"))["deleted"] is False
        print("PASS: logout/login persistence, fresh profile budget, no automatic restore, delete and consent invalidation")


if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("MEMORY_CHECK_OK")
