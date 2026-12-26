"""Real authenticated MCP test against the source catalogue and isolated accounts."""
import asyncio
import secrets
from unittest.mock import patch
from twiggy_mcp import check
from twiggy_mcp.app import store
from twiggy_auth.app import Profile
from twiggy_genie.agent import Genie
from twiggy_catalog.__main__ import read_source
from twiggy_search.api import travel
from types import SimpleNamespace


async def exercise(url):
    def token():
        name="opt_"+secrets.token_hex(8)
        pw=secrets.token_urlsafe(24)
        store.register(name,pw,Profile(city="Bengaluru",diet="veg",allergens=["peanut"],budget=1000).model_dump_json())
        return store.login(name,pw)
    point=dict(lat=12.9716,lng=77.5946)
    restaurants,dishes,_=read_source()
    ds={x["id"]:x for x in dishes};rs={x["id"]:x for x in restaurants}
    async with check.connect(url+"/mcp",token()) as a,check.connect(url+"/mcp",token()) as b:
        old=await check.tool(a,"add_to_cart",revision=0,dish_id="D2853",quantity=2)
        params=dict(revision=old["revision"],diet="veg",exclude=["peanut"],max_total=1000,q="rice",**point)
        result=await check.tool(a,"compare_cart",**params)
        assert result["options"],result
        assert await check.tool(a,"get_cart")==old
        for option in result["options"]:
            d=ds[option["dish_id"]];r=rs[d["restaurant_id"]]
            assert d["name"]==ds["D2853"]["name"] and d["veg_type"]=="veg" and "peanut" not in d["allergens"]
            assert r["city"]=="Bengaluru" and r["is_open"]
            assert option["quantity"]==2 and option["total_inr"]==2*d["price"]
            assert option["eta_minutes"]==travel(SimpleNamespace(**r),SimpleNamespace(**point))+d["prep_minutes"]
            assert option["savings_inr"]==old["total_inr"]-option["total_inr"]>=0
            assert option["saved_minutes"]==result["current"]["eta_minutes"]-option["eta_minutes"]>=0
            assert option["savings_inr"] or option["saved_minutes"]
        chosen=result["options"][0]
        offer=dict(params,dish_id=chosen["dish_id"],offer_token=chosen["offer_token"])
        await check.tool(a,"swap_cart",True,**dict(offer,offer_token="0"*64))
        await check.tool(a,"swap_cart",True,**dict(offer,q="paneer"))
        await check.tool(a,"swap_cart",True,**dict(offer,revision=999))
        await check.tool(b,"compare_cart",True,**params)
        other=await check.tool(b,"add_to_cart",revision=0,dish_id="D2853",quantity=2)
        await check.tool(b,"swap_cart",True,**offer)
        assert await check.tool(b,"get_cart")==other
        assert await check.tool(a,"get_cart")==old
        quote=await check.tool(a,"preview_order",revision=old["revision"],**point)
        swapped=await check.tool(a,"swap_cart",**offer)
        assert swapped["revision"]==old["revision"]+1
        assert swapped["items"][0]["dish_id"]==chosen["dish_id"] and swapped["total_inr"]==chosen["total_inr"]
        await check.tool(a,"swap_cart",True,**offer)
        await check.tool(a,"place_order",True,quote_id=quote["quote_id"],confirmed=True)
        assert await check.tool(a,"get_cart")==swapped
        # Chat route exercises actual MCP and only accepts the most recent offer.
        g=Genie(b,**point)
        g.filters=dict(q="rice",diet="veg",exclude=["peanut"],quantity=2,max_total=1000)
        g.remembered=(other["revision"],[("D2853",2,other["items"][0]["unit_inr"])])
        assert "Cart alternatives" in await g.turn("optimize cart")
        assert g.router.last_route=="compare_cart" and g.cart_offer
        assert await check.tool(b,"get_cart")==other
        await g.turn("cart")
        assert "Compare cart first" in await g.turn("switch 1")
        await g.turn("optimize cart")
        assert "Cart switched" in await g.turn("switch 1")
        assert g.router.last_route=="swap_cart" and not g.order_id and not g.quote
        await g.turn("preview")
        assert g.quote and not g.order_id
        await g.turn("confirm")
        assert g.order_id
        print("PASS: same name and quantity; real cost/ETA; no tradeoffs; profile filters; stale/foreign offers rejected")
        print("PASS: atomic switch, old consent invalidated, explicit new preview and simulated confirmation")
        print("Example:",result["current"]["total_inr"],"→",chosen["total_inr"],"INR;",result["current"]["eta_minutes"],"→",chosen["eta_minutes"],"min")


if __name__=="__main__":
    if not __debug__:raise SystemExit("Enable assertions")
    with patch.object(check,"run_checks",exercise):asyncio.run(check.main())
    print("CART_OPTIMIZATION_CHECK_OK")
