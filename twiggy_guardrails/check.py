"""Exercise authenticated backend guardrails through the actual MCP transport."""
import asyncio
import secrets
from unittest.mock import patch
from twiggy_auth import store
from twiggy_auth.app import Profile
from twiggy_genie.agent import Genie
from twiggy_mcp import check
from twiggy_mcp.check import connect,tool


async def exercise(url):
    def account():
        name="guard_"+secrets.token_hex(5)
        password=secrets.token_urlsafe(24)
        profile=Profile(city="Bengaluru",diet="veg",budget=10000,allergens=["peanut"])
        store.register(name,password,profile.model_dump_json())
        return store.login(name,password)
    a,b=account(),account()
    point=dict(lat=12.9716,lng=77.5946)
    async with connect(url+"/mcp",a) as alice,connect(url+"/mcp",b) as bob:
        c=await tool(alice,"add_to_cart",dish_id="D0001",quantity=7,revision=0)
        assert c["total_inr"]==2401
        args=dict(revision=c["revision"],**point)
        for limits in [dict(diet="nonveg"),dict(max_total=2400),dict(max_eta=1),dict(max_spice=3),
                       dict(min_spice=5,max_spice=0)]:
            await tool(alice,"preview_order",True,**args,**limits)
        for tag in c["items"][0]["allergens"]:
            await tool(alice,"preview_order",True,**args,exclude=[tag])
        async def preview():
            return (await tool(alice,"preview_order",**args,diet="veg",exclude=["peanut"]))["quote_id"]
        async def first(q):
            result=await tool(alice,"place_order",quote_id=q,confirmed=True)
            assert result["requires_second_confirmation"] and "order_id" not in result
            assert result["total_inr"]==2401 and result["quote_id"]==q
            return result["confirmation_challenge"]
        q=await preview()
        fake="a"*32
        await tool(alice,"place_order",True,quote_id=q,confirmed=True,confirmation_challenge=fake)
        challenge=await first(q)
        assert challenge==await first(q)
        assert (await tool(alice,"get_cart"))["total_inr"]==2401
        await tool(bob,"place_order",True,quote_id=q,confirmed=True,confirmation_challenge=challenge)
        assert not (await tool(bob,"cancel_preview",quote_id=q))["cancelled"]
        await tool(alice,"place_order",True,quote_id=q,confirmed=True,confirmation_challenge=fake)
        assert (await tool(alice,"cancel_preview",quote_id=q))["cancelled"]
        await tool(alice,"place_order",True,quote_id=q,confirmed=True,confirmation_challenge=challenge)
        q=await preview()
        newer=await first(q)
        assert newer!=challenge
        await tool(alice,"place_order",True,quote_id=q,confirmed=True,confirmation_challenge=challenge)
        order=await tool(alice,"place_order",quote_id=q,confirmed=True,confirmation_challenge=newer)
        assert order["total_inr"]==2401 and order["order_id"]
        retry=await tool(alice,"place_order",quote_id=q,confirmed=True,confirmation_challenge=newer)
        assert retry["order_id"]==order["order_id"]
        assert not (await tool(alice,"get_cart"))["items"]
        print("PASS: requested limits, server challenge, cross-account isolation, cancellation, stale challenge and idempotency")
        # A real catalogue item with dairy is rejected by a quote-specific
        # exclusion even though the saved account permits dairy.
        current=await tool(alice,"get_cart")
        dairy=await tool(alice,"add_to_cart",dish_id="D0151",quantity=1,revision=current["revision"])
        assert "dairy" in dairy["items"][0]["allergens"]
        await tool(alice,"preview_order",True,revision=dairy["revision"],exclude=["dairy"],**point)
        quote=await tool(alice,"preview_order",revision=dairy["revision"],**point)
        profile=Profile(city="Bengaluru",diet="veg",budget=9000,allergens=["peanut"])
        store.replace_profile(store.current(a)["id"],profile.model_dump_json())
        await tool(alice,"place_order",True,quote_id=quote["quote_id"],confirmed=True)
        await tool(alice,"clear_cart",revision=dairy["revision"])
        print("PASS: catalogue dairy exclusion and profile-change invalidation")
        g=Genie(alice,**point)
        await g.turn("veg under 500")
        assert g.options
        await g.turn("add 1")
        await g.turn("preview")
        assert g.quote
        key=g.quote["quote_id"]
        assert "No order sent" in await g.turn("confirm again")
        await g.turn("cancel")
        await tool(alice,"place_order",True,quote_id=key,confirmed=True)
        assert not g.order_id
        await g.turn("preview")
        key=g.quote["quote_id"]
        await g.turn("con\u200bfirm")
        await tool(alice,"place_order",True,quote_id=key,confirmed=True)
        print("PASS: chat cancellation invalidates backend quote, out-of-order confirmation and invisible characters")

if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("GUARDRAILS_CHECK_OK")
