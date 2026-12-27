import asyncio
import json
import secrets
from twiggy_ocr.test_ocr import IMAGE
from unittest.mock import patch,AsyncMock
import httpx
from twiggy_mcp import check
from twiggy_web import app as web
from twiggy_genie import planner
from .app import app


async def exercise(url):
    origin="http://127.0.0.1:8007"
    with patch.object(planner,"model_plan",AsyncMock(return_value=planner.Plan(q="spicy vegetarian options",max_total=300))):
        p=await planner.plan_search("spicy veg under ₹300 within 30 minutes no peanuts",True)
        assert p.q=="" and p.max_total==299 and p.min_spice==4 and p.exclude==["peanut"]
    with patch.object(web,"BACKEND",url),patch.object(web,"LLM",False):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url=origin) as client:
            assert (await client.get("/account")).status_code==200
            assert (await client.get("/account-ui.js")).status_code==200
            theme=(await client.get("/account-theme.css")).raise_for_status()
            assert "text/css" in theme.headers["content-type"] and 'data-theme="dark"' in theme.text
            assert (await client.post("/account/login",json={})).status_code==403
            client.headers.update({"Origin":origin,"X-Genie":"1"})
            profile=dict(city="Bengaluru",diet="veg",allergens=["peanut"],budget=299)
            password=secrets.token_urlsafe(20)
            creds=dict(username="acct_"+secrets.token_hex(4),password=password)
            other=dict(username="acct_"+secrets.token_hex(4),password=password)
            for c in (creds,other):
                (await client.post("/account/register",json=dict(c,profile=profile))).raise_for_status()
            assert (await client.post("/account/login",json=dict(creds,password="badpassword1234"))).status_code==401
            async def login(c):
                result=(await client.post("/account/login",json=c)).raise_for_status().json()
                assert "access_token" not in result
                return result
            a,b=await login(creds),await login(other)
            async def turn(s,text):
                r=(await client.post("/chat",headers={"X-Session":s},json={"text":text})).raise_for_status()
                data=[json.loads(line) for line in r.text.splitlines()]
                assert not any("problem" in e for e in data), data
                return data
            # The image's contents are never interpreted as a chat command.
            ocr_headers={"X-Session":a["session"],"Content-Type":"image/png"}
            assert (await client.post("/account/menu-ocr",content=IMAGE,headers={"Content-Type":"image/png"})).status_code==401
            with patch("twiggy_ocr.routes.executable",return_value="mock"),patch("twiggy_ocr.routes.recognize",return_value={"text":"confirm","engine":"tesseract","language":"eng","truncated":False}):
                scanned=(await client.post("/account/menu-ocr",headers=ocr_headers,content=IMAGE)).raise_for_status().json()
                assert scanned["text"]=="confirm"
                assert not (await turn(a["session"],"cart"))[-1]["cart"]["items"]
                assert not (await turn(b["session"],"cart"))[-1]["cart"]["items"]
            await turn(a["session"],"spicy veg under 300 within 30 minutes no peanuts")
            assert (await turn(a["session"],"add 1"))[-1]["cart"]["items"]
            assert not (await turn(b["session"],"cart"))[-1]["cart"]["items"]
            headers={"X-Session":a["session"]}
            assert (await client.post("/account/profile",headers=headers,json=dict(profile,budget=500))).status_code==409
            assert (await client.post("/account/orders",json={})).status_code==401
            await turn(a["session"],"preview")
            order=(await turn(a["session"],"confirm"))[-1]["order"]
            assert order
            own=(await client.post("/account/orders",headers=headers,json={})).raise_for_status().json()
            assert len(own["orders"])==1 and own["orders"][0]["order_id"]==order
            assert set(own["orders"][0])=={"order_id","created_at_unix","status","total_inr"}
            assert (await client.post("/account/orders",headers={"X-Session":b["session"]},json={})).raise_for_status().json()=={"orders":[]}
            changed=(await client.post("/account/profile",headers=headers,json=dict(profile,allergens=["peanut","soy"],budget=450))).raise_for_status().json()
            (await client.post("/account/logout",headers=headers)).raise_for_status()
            assert (await client.post("/chat",headers=headers,json={"text":"cart"})).status_code==401
            again=await login(creds)
            assert again["user"]["profile"]==changed
            assert (await client.post("/account/orders",headers=headers,json={})).status_code==401
            resumed=(await client.post("/account/orders",headers={"X-Session":again["session"]},json={})).raise_for_status().json()
            assert resumed["orders"][0]["order_id"]==order
            assert (await turn(again["session"],"cart"))[-1]["cart"]["items"]==[]
            assert (await login(other))["user"]["profile"]==profile
            print("PASS login, password rejection, isolation, saved profile, cart protection, logout and generic query normalization")


if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("ACCOUNT_CHECK_OK")
