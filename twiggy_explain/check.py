"""Check evidence through authenticated real local MCP, including stricter saved profile."""
import asyncio
import secrets
from unittest.mock import patch
from twiggy_auth.app import Profile
from twiggy_auth import store
from twiggy_mcp import check
from twiggy_mcp.check import connect,tool


async def exercise(url):
    profile=Profile(city="Bengaluru",diet="veg",budget=275,allergens=["peanut"])
    username,password="explain_"+secrets.token_hex(5),secrets.token_urlsafe(24)
    store.register(username,password,profile.model_dump_json())
    token=store.login(username,password)
    params=dict(diet="any",max_total=299,exclude=["dairy"],max_eta=30,lat=12.9716,lng=77.5946)
    async with connect(url+"/mcp",token) as client:
        for name,extra in [("search_dishes",{}),("recommend_dishes",{"use_history":True}),
                           ("semantic_search",{"phrase":"nashta"}),("suggest_alternatives",{"q":"unavailablexyz"})]:
            result=await tool(client,name,**params,**extra)
            assert result["items"],name
            for i,row in enumerate(result["items"],1):
                x=row["explanation"]
                c={a["label"]:a for a in x["checks"]}
                assert x["position"]==i and c["Budget"]["required"]=="≤ ₹275"
                assert c["Budget"]["actual"]==f"₹{row['subtotal_inr']}"
                assert c["Budget"]["headroom"]==f"₹{275-row['subtotal_inr']} remaining"
                assert c["Diet"]["required"]=="veg"
                assert c["Catalogue tags"]["required"]=="exclude dairy, peanut"
                assert c["Simulated ETA"]["actual"]==f"{row['eta_minutes']} min"
                assert "_score_components" not in row
                if name in ("recommend_dishes","semantic_search"):
                    assert abs(sum(p["contribution"] for p in x["components"])-x["score"])<.00001
                else:
                    assert x["score"] is None and not x["components"]
                if name=="suggest_alternatives":
                    assert "Dish name" not in c
            print("PASS:",name,"effective filters and rank evidence")
        assert not (await tool(client,"get_cart"))["items"]
        print("PASS: all explanations read-only; no cart or order action")


if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("EXPLAINABLE_AI_CHECK_OK")
