"""Exercise real authenticated MCP handoffs, including explicit order consent."""
import asyncio
import secrets
from unittest.mock import patch
from twiggy_mcp import check
from twiggy_mcp.app import store
from twiggy_auth.app import Profile
from twiggy_genie.agent import Genie
from twiggy_genie.planner import Blocked


async def exercise(url):
    def token():
        name="agent_"+secrets.token_hex(8)
        password=secrets.token_urlsafe(24)
        store.register(name,password,Profile(city="Bengaluru",diet="veg",allergens=["peanut"],budget=1500).model_dump_json())
        return store.login(name,password)
    async with check.connect(url+"/mcp",token()) as client,check.connect(url+"/mcp",token()) as other:
        g=Genie(client,12.9716,77.5946)
        async def turn(text,route,expected):
            answer=await g.turn(text)
            assert g.router.last_route==route,(text,g.router.last_route)
            observed=[(e["agent"],e["tool"]) for e in g.router.events]
            assert observed==expected,(text,observed)
            assert all(e["state"]=="done" for e in g.router.events)
            assert g.router.route=="observe"
            assert all(set(e)=={"agent","tool","route","state"} for e in g.router.events)
            return answer
        await turn("spicy veg under 300 within 30 minutes no peanuts","search",[("Search","search_dishes")])
        assert g.options
        await turn("save search","save_memory",[("Cart","get_cart"),("Memory","save_search_memory")])
        await turn("new search","guard",[])
        await turn("recall search","recall_memory",[("Cart","get_cart"),("Memory","get_search_memory"),("Search","search_dishes")])
        await turn("add 1","select_dish",[("Cart","get_cart"),("Cart","add_to_cart")])
        await turn("preview","preview",[("Cart","get_cart"),("Checkout","preview_order")])
        assert g.quote and not g.order_id
        await turn("cancel","guard",[("Safety","cancel_preview")])
        await turn("confirm","confirm",[])
        assert not g.order_id
        await turn("preview","preview",[("Cart","get_cart"),("Checkout","preview_order")])
        await turn("confirm","confirm",[("Checkout","place_order")])
        assert g.order_id
        await turn("status","status",[("Order status","get_order_status")])
        assert not (await check.tool(other,"get_cart"))["items"]
        await check.tool(other,"get_order_status",True,order_id=g.order_id)
        try:
            await g.call("place_order")
            raise AssertionError("out-of-turn mutation allowed")
        except Blocked:
            pass
        print("PASS: Search → Memory → Cart → Checkout → Safety → Checkout → Order status; no automatic orders")
        print("PASS: per-account isolation, bounded agent tools, no direct out-of-turn writes")


if __name__=="__main__":
    if not __debug__:raise SystemExit("Enable assertions")
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("ORCHESTRATOR_CHECK_OK")
