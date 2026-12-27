"""Real authenticated MCP recovery and independent source-data assertions."""
import asyncio
import secrets
from types import SimpleNamespace
from unittest.mock import patch
from twiggy_auth import store
from twiggy_auth.app import Profile
from twiggy_catalog.__main__ import read_source
from twiggy_genie.agent import Genie
from twiggy_mcp import check
from twiggy_mcp.check import connect,tool
from twiggy_search.api import travel


async def exercise(url):
    restaurants,dishes,_=read_source()
    shops={x["id"]:x for x in restaurants}
    menu={x["id"]:x for x in dishes}
    profile=Profile(city="Bengaluru",diet="veg",budget=275,allergens=["peanut"])
    user,password="alt_"+secrets.token_hex(5),secrets.token_urlsafe(24)
    store.register(user,password,profile.model_dump_json())
    token=store.login(user,password)
    point=dict(lat=12.9716,lng=77.5946)
    args=dict(q="pizza",diet="veg",exclude=["dairy"],max_total=299,max_eta=30,min_spice=4,**point)
    async with connect(url+"/mcp",token) as client:
        empty=await tool(client,"search_dishes",**args)
        assert not empty["items"]
        result=await tool(client,"suggest_alternatives",**args)
        assert result["mode"]=="alternatives" and result["relaxed_fields"]==["q"] and result["items"]
        expected=set()
        for row in dishes:
            r=shops[row["restaurant_id"]]
            eta=row["prep_minutes"]+travel(SimpleNamespace(**r),SimpleNamespace(**point))
            if (r["city"]=="Bengaluru" and r["is_open"] and row["veg_type"]=="veg" and
                not {"peanut","dairy"}.intersection(row["allergens"]) and
                row["price"]<=275 and row["spice_level"]>=4 and eta<=30):
                expected.add(row["id"])
        assert expected and {d["id"] for d in result["items"]}==expected
        for row in result["items"]:
            d=menu[row["id"]];r=shops[d["restaurant_id"]]
            assert row["price"]==d["price"]==row["subtotal_inr"]
            assert row["eta_minutes"]==d["prep_minutes"]+travel(SimpleNamespace(**r),SimpleNamespace(**point))
            assert row["alternative_kind"]=="different dish" and "description" not in row
        for edits in [dict(max_total=1),dict(max_eta=1),dict(restaurant_q="Nonexistent restaurant"),
                      dict(cuisine="Nonexistent cuisine"),dict(quantity=100),dict(max_spice=3,min_spice=0)]:
            response=await tool(client,"suggest_alternatives",**{**args,**edits})
            if edits==dict(max_spice=3,min_spice=0):
                assert all(row["spice_level"]<=3 for row in response["items"])
            else:
                assert not response["items"]
        exact=await tool(client,"suggest_alternatives",**{**args,"q":"dosa"})
        assert exact["mode"]=="exact_available" and not exact["relaxed_fields"] and exact["items"]
        for edits in [dict(diet="nonveg"),dict(user_id="other"),dict(max_total="299"),dict(exclude=["sesame"]),dict(q="")]:
            await tool(client,"suggest_alternatives",True,**{**args,**edits})
        assert not (await tool(client,"get_cart"))["items"]
        print("PASS: exact recovery, independent source filters, empty eligible pool, strict typed inputs and read-only behavior")
        g=Genie(client,**point)
        assert "first" in await g.turn("alternatives")
        await g.turn("spicy veg pizza under 300 within 30 minutes no dairy")
        assert not g.options and g.alternative_ready and "suggest_alternatives" not in g.trace
        assert "Which dish" in await g.turn("add 1")
        # A different intervening turn invalidates the old offer.
        assert "first" in await g.turn("alternatives")
        await g.turn("pizza")
        assert g.alternative_ready
        reply=await g.turn("alternatives")
        assert reply.startswith("Search:") and g.alternative_mode and g.options
        assert {"q","max_total","max_eta","exclude","min_spice"}<=g.filters.keys()
        assert not (await tool(client,"get_cart"))["items"]
        assert "only" in await g.turn("save search")
        await g.turn("add 1")
        await g.turn("preview")
        assert g.quote and g.quote["delivery"]["exclude"]==["dairy"] and not g.order_id
        assert g.quote["total_inr"]<=275
        await g.turn("confirm")
        assert g.order_id
        print("PASS: explicit alternative opt-in, stale offer rejection, no memory confusion, preview and confirmation")
        # Use a cuisine not present in a real city; no new catalogue rows.
        fresh=Genie(client,**point)
        assert "first" in await fresh.turn("other cuisines")
        # Bengaluru has no Biryani cuisine. Set up a typed literal plan directly
        # (the general language parser need not recognize this cuisine label).
        from twiggy_genie.planner import Plan
        async def cuisine_search():
            fresh.router.begin()
            try:
                fresh.router.select("search")
                return await fresh.search(Plan(cuisine="Biryani",diet="veg",exclude=["dairy"],
                                              max_total=299,max_eta=30,min_spice=4))
            finally:
                fresh.router.end()
        assert "other cuisines" in await cuisine_search()
        assert not fresh.options and fresh.alternative_ready
        assert "first" in await fresh.turn("alternatives")
        assert "first" in await fresh.turn("other cuisines")
        await cuisine_search()
        reply=await fresh.turn("other cuisines")
        assert reply.startswith("Search:") and fresh.alternative_mode and fresh.options
        assert fresh.filters["cuisine"]=="Biryani" and not fresh.filters["q"]
        assert all(x["id"] in expected for x in fresh.options)
        assert all(x["alternative_kind"]=="different cuisine" for x in fresh.options)
        assert not (await tool(client,"get_cart"))["items"]
        assert "only" in await fresh.turn("save search")
        await fresh.turn("add 1")
        await fresh.turn("preview")
        assert fresh.quote and fresh.quote["total_inr"]<=275 and fresh.quote["delivery"]["exclude"]==["dairy"]
        await fresh.turn("cancel")
        await fresh.turn("clear")
        for invalid in [dict(q="dosa",cuisine="Biryani",broaden="cuisine"),dict(q="",cuisine="",broaden="cuisine"),dict(q="",cuisine="Biryani")]:
            await tool(client,"suggest_alternatives",True,**{**args,**invalid})
        print("PASS: cuisine-only opt-in, stale and ambiguous commands rejected, original filters, independent eligibility, cart preview")


    # Natural-language end-to-end cuisine recovery in a different catalogue city.
    from step11.app import CENTERS
    profile=Profile(city="Mumbai",diet="veg",budget=149,allergens=["tree_nut"])
    user,password="alt_"+secrets.token_hex(5),secrets.token_urlsafe(24)
    store.register(user,password,profile.model_dump_json())
    token=store.login(user,password)
    point=dict(zip(("lat","lng"),CENTERS[profile.city]))
    async with connect(url+"/mcp",token) as client:
        g=Genie(client,**point)
        answer=await g.turn("veg desserts under 150 no tree nut")
        assert "other cuisines" in answer and not g.options
        assert "suggest_alternatives" not in g.trace
        answer=await g.turn("other cuisines")
        assert answer.startswith("Search:") and g.options and g.alternative_mode
        for item in g.options:
            d=menu[item["id"]];shop=shops[d["restaurant_id"]]
            assert shop["city"]==profile.city and shop["is_open"] and shop["cuisine"]!="Desserts"
            assert d["veg_type"]=="veg" and d["price"]<=149 and "tree_nut" not in d["allergens"]
        assert not (await tool(client,"get_cart"))["items"]
        print("PASS: natural language unavailable cuisine recovery with original city, diet, saved budget and tag exclusions")


if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("ALTERNATIVES_CHECK_OK")
