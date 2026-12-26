"""Real MCP over TCP, temporary user database, official read-only catalogue."""
import asyncio
import logging
from pathlib import Path
import secrets
import socket
from tempfile import TemporaryDirectory

import uvicorn
from twiggy_mcp.app import app, store
from twiggy_mcp.check import connect, tool
from twiggy_auth.app import Profile
from twiggy_genie.agent import Genie


async def checks(url):
    def account(budget):
        profile = Profile(city="Bengaluru", diet="veg", allergens=["peanut"], budget=budget)
        username, password = "meal_"+secrets.token_hex(5), secrets.token_urlsafe(24)
        store.register(username,password,profile.model_dump_json())
        return store.login(username,password)
    a,b=account(1500),account(1500)
    point=dict(lat=12.9716,lng=77.5946)
    request=dict(people=4,max_total=1500,diet="veg",exclude=["peanut"],**point)
    async with connect(url+"/mcp",a) as alice,connect(url+"/mcp",b) as bob:
        result=await tool(alice,"plan_meal",**request)
        assert result["plans"] and len(result["plans"])<=3
        assert result["effective_budget"]==1500
        for plan in result["plans"]:
            assert sum(x["quantity"] for x in plan["items"])==4
            assert len({x["restaurant_id"] for x in plan["items"]})==1
            assert sum(x["quantity"]*x["price"] for x in plan["items"])==plan["total_inr"]<=1500
            assert all(x["veg_type"]=="veg" and "peanut" not in x["allergens"] for x in plan["items"])
        chosen=result["plans"][0]
        assert not (await tool(alice,"get_cart"))["items"]
        assert len(chosen["items"])>=2, "fixture must exercise multiple dishes"
        selection=dict(**request,revision=0,expected_total=chosen["total_inr"],
                       items={x["id"]:x["quantity"] for x in chosen["items"]})
        before=await tool(alice,"get_cart")
        await tool(alice,"add_meal",True,**{**selection,"expected_total":0})
        await tool(alice,"add_meal",True,**{**selection,"revision":99})
        await tool(alice,"add_meal",True,**{**selection,"max_total":1})
        await tool(alice,"add_meal",True,**{**selection,"max_eta":1})
        await tool(alice,"add_meal",True,**{**selection,"items":{"D0010":4}})
        await tool(alice,"add_meal",True,**{**selection,"items":{"D0001":True}})
        await tool(alice,"add_meal",True,**{**selection,"items":{"D0001":2,"D0301":2}})
        observed_tags=sorted({tag for x in chosen["items"] for tag in x["allergens"]})
        assert observed_tags, "fixture must exercise extra allergen restriction"
        await tool(alice,"add_meal",True,**{**selection,"exclude":["peanut",observed_tags[0]]})
        if any(not i["jain_friendly"] for i in chosen["items"]):
            await tool(alice,"add_meal",True,**{**selection,"diet":"jain"})
        await tool(alice,"add_meal",True,**{**selection,"user_id":"other"})
        assert await tool(alice,"get_cart")==before
        print("PASS: read-only plan, one restaurant, real prices, diet/allergens, invalid batch atomicity")
        genie=Genie(alice,**point,use_model=False)
        answer=await genie.turn("meal for 4 under 1500 veg no peanut")
        assert "Group meal options" in answer and genie.meals
        assert not genie.order_id and not (await tool(alice,"get_cart"))["items"]
        assert "Preview first" in await genie.turn("confirm")
        assert "Plan a group meal first" in await genie.turn("add meal 1")
        await genie.turn("meal for 4 under 1500 veg no peanut")
        assert "No order sent" in await genie.turn("add meal 1")
        cart=await tool(alice,"get_cart")
        assert len(cart["items"])>=2 and cart["total_inr"]<=1499
        assert not (await tool(bob,"get_cart"))["items"]
        assert "Group meal quantities are fixed" in await genie.turn("quantity 2")
        await genie.turn("preview")
        assert genie.quote and not genie.order_id
        await genie.turn("cancel")
        assert "Preview first" in await genie.turn("confirm")
        await genie.turn("preview")
        await genie.turn("confirm")
        assert genie.order_id
        status=await tool(alice,"get_order_status",order_id=genie.order_id)
        assert status["total_inr"]==cart["total_inr"] and status["simulated"]
        await tool(bob,"get_order_status",True,order_id=genie.order_id)
        print("PASS: group plan → atomic multi-item cart → preview → cancel/re-preview → explicit receipt")
        print("Sample group:", chosen["restaurant_name"], [(x["name"],x["quantity"]) for x in chosen["items"]],chosen["total_inr"])
    c=account(100)
    async with connect(url+"/mcp",c) as low:
        result=await tool(low,"plan_meal",**request)
        assert result["effective_budget"]==100 and not result["plans"]
        assert not (await tool(low,"get_cart"))["items"]
        print("PASS: saved budget applied to entire group, no matches without relaxing it")


async def main():
    if not __debug__: raise RuntimeError("Enable assertions")
    logging.getLogger("mcp").setLevel(logging.WARNING)
    with TemporaryDirectory() as temp,socket.socket() as sock:
        store.DATABASE=Path(temp)/"meal-check.sqlite3"
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,log_level="warning",access_log=False))
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            for _ in range(200):
                if server.started:break
                if task.done(): await task;raise RuntimeError("startup failed")
                await asyncio.sleep(.05)
            else: raise RuntimeError("startup timeout")
            await checks(f"http://127.0.0.1:{port}")
        finally:
            server.should_exit=True
            await task
    print("MEAL_CHECK_OK")


if __name__=="__main__":
    asyncio.run(main())
