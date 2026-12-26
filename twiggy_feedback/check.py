"""Real account-private vote lifecycle and opt-in ranking."""
import asyncio,secrets
from unittest.mock import patch
from twiggy_auth.app import Profile
from twiggy_auth import store
from twiggy_catalog.__main__ import read_source
from twiggy_genie.agent import Genie
from twiggy_mcp import check
from twiggy_mcp.check import connect,tool

async def exercise(url):
    point=dict(lat=12.9716,lng=77.5946)
    def account():
        profile=Profile(city="Bengaluru",diet="veg",budget=275,allergens=["peanut"])
        username="feedback_"+secrets.token_hex(6);password=secrets.token_urlsafe(24)
        store.register(username,password,profile.model_dump_json())
        return store.login(username,password)
    token_a,token_b=account(),account()
    async with connect(url+"/mcp",token_a) as a,connect(url+"/mcp",token_b) as b:
        params=dict(diet="veg",max_total=275,exclude=["dairy"],limit=20,**point)
        cold=await tool(a,"feedback_recommend",**params)
        assert cold["mode"]=="feedback_cold_start" and cold["items"] and cold["feedback_count"]==0
        chosen=cold["items"][0]["id"]
        for extra in ({"dish_id":"D9999"},{"confirmed":False},{"confirmed":"true"},{"user_id":"foreign"}):
            await tool(a,"record_feedback",True,**{**dict(dish_id=chosen,vote="like",confirmed=True),**extra})
        rating_before=await tool(a,"recommend_dishes",**params)
        assert (await tool(a,"record_feedback",dish_id=chosen,vote="like",confirmed=True))["recorded"]
        learned=await tool(a,"feedback_recommend",**params)
        assert learned["feedback_count"]==1 and learned["mode"]=="feedback"
        target=next(r for r in learned["items"] if r["id"]==chosen)
        assert "liked" in target["recommendation_reasons"][0]
        assert all(r["subtotal_inr"]<=275 and r["veg_type"]=="veg" and not {"peanut","dairy"}&set(r["allergens"]) for r in learned["items"])
        assert (await tool(b,"feedback_recommend",**params))==cold
        assert (await tool(a,"recommend_dishes",**params))==rating_before
        await tool(a,"record_feedback",dish_id=chosen,vote="dislike",confirmed=True)
        assert (await tool(a,"feedback_recommend",**params))["feedback_count"]==1
        await tool(a,"clear_feedback",True,confirmed=False)
        assert (await tool(a,"clear_feedback",confirmed=True))["deleted"]==1
        assert (await tool(a,"feedback_recommend",**params))==cold
        # Fill the owner's test fixture to the retention cap, then ensure
        # the real write prunes only that account and keeps the new vote.
        owner=store.current(token_a)["id"];other=store.current(token_b)["id"]
        _,dishes,_=read_source()
        fixture=[d["id"] for d in dishes if d["id"]!=chosen][:100]
        with store.connection() as conn:
            conn.executemany("INSERT INTO dish_feedback(owner,dish_id,vote,updated_at) VALUES(?,?,?,?)",
                             [(owner,did,1,i) for i,did in enumerate(fixture)])
            conn.execute("INSERT INTO dish_feedback(owner,dish_id,vote,updated_at) VALUES(?,?,?,?)",(other,chosen,-1,0))
        await tool(a,"record_feedback",dish_id=chosen,vote="like",confirmed=True)
        with store.connection() as conn:
            assert conn.execute("SELECT count(*) FROM dish_feedback WHERE owner=?",(owner,)).fetchone()[0]==100
            assert conn.execute("SELECT vote FROM dish_feedback WHERE owner=? AND dish_id=?",(owner,chosen)).fetchone()[0]==1
            assert conn.execute("SELECT vote FROM dish_feedback WHERE owner=? AND dish_id=?",(other,chosen)).fetchone()[0]==-1
        assert (await tool(a,"clear_feedback",confirmed=True))["deleted"]==100
        assert (await tool(b,"clear_feedback",confirmed=True))["deleted"]==1
        g=Genie(a,**point)
        await g.turn("veg under 300")
        assert g.options and "Saved your like" in await g.turn("like 1")
        assert g.trace==["record_feedback"] and not g.order_id
        await g.turn("new search")
        assert "Explicit feedback ranking" in await g.turn("recommend feedback | veg | under 300")
        assert g.trace==["feedback_recommend"] and g.options
        await g.turn("forget feedback");assert not g.options
        assert not (await tool(a,"get_cart"))["items"] and not (await tool(b,"get_cart"))["items"]
        assert (await tool(b,"feedback_recommend",**params))["feedback_count"]==0
        print("PASS: explicit vote, bounded unique record, profile constraints, cross-account isolation, deletion, opt-in ranking")

if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("FEEDBACK_CHECK_OK")
