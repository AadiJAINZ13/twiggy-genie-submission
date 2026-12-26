"""Actual loopback commerce/MCP + account stream; no external inference."""
import asyncio
import json
import secrets
from unittest.mock import patch, AsyncMock
from twiggy_genie.planner import Plan, ProviderUnavailable
import httpx
from twiggy_mcp import check
from twiggy_web import app as web
from step11.app import app


async def exercise(url):
    origin="http://127.0.0.1:8007"
    with patch.object(web,"BACKEND",url),patch.object(web,"LLM",False):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url=origin) as client:
            assert (await client.post("/account/analytics")).status_code==403
            assert (await client.post("/account/trace")).status_code==403
            client.headers.update({"Origin":origin,"X-Genie":"1"})
            assert (await client.post("/account/analytics")).status_code==401
            assert (await client.post("/account/trace")).status_code==401
            profile=dict(city="Bengaluru",diet="veg",allergens=["peanut"],budget=299)
            async def account():
                cred=dict(username="metrics_"+secrets.token_hex(4),password=secrets.token_urlsafe(24))
                (await client.post("/account/register",json={**cred,"profile":profile})).raise_for_status()
                login=(await client.post("/account/login",json=cred)).raise_for_status().json()
                assert login["analytics"]["turns"]==0
                return cred,{"X-Session":login["session"]}
            creds,a=await account()
            _,b=await account()
            async def report(headers):
                return (await client.post("/account/analytics",headers=headers)).raise_for_status().json()
            # Boundary rejection must not reach an authenticated chat turn.
            invalid=await client.post("/chat",headers={**a,"Content-Type":"application/json"},
                                      content=b'{"text":"fixture","text":"other"}')
            assert invalid.status_code==422 and "fixture" not in invalid.text
            duplicate=await client.post("/account/trace",headers=[
                ("X-Session",a["X-Session"]),("X-Session",b["X-Session"])])
            assert duplicate.status_code==400
            assert (await report(a))["turns"]==0 and (await report(b))["turns"]==0
            total_calls=0
            for text in ("spicy veg under 300 within 30 minutes no peanuts","add 1","preview","confirm","status","confirm"):
                r=(await client.post("/chat",headers=a,json={"text":text})).raise_for_status()
                events=[json.loads(x) for x in r.text.splitlines()]
                assert not any("problem" in e for e in events),events
                total_calls+=sum(e.get("state")=="running" for e in events)
                data=events[-1]
                assert data["analytics"]["tool_calls"]==total_calls
                assert data["analytics"]==await report(a)
            stats=await report(a)
            assert stats["turns"]==6 and stats["simulated_orders_observed"]==1
            assert stats["median_ms"]>0 and stats["p95_ms"]>=stats["median_ms"]
            assert stats["tool_failures"]==0
            assert (await report(b))["turns"]==0
            trace=(await client.post("/account/trace",headers=a)).raise_for_status()
            assert trace.headers["cache-control"]=="no-store"
            exported=trace.json()
            assert exported["summary"]==stats and len(exported["turns"])==6
            assert sum(len(t["tool_attempts"]) for t in exported["turns"])==total_calls
            assert not any(k in trace.text for k in (creds["username"],creds["password"],data["order"],"spicy veg under 300",a["X-Session"]))
            assert (await client.post("/account/trace",headers=b)).raise_for_status().json()["turns"]==[]
            # Provider routing is mocked but the account stream and MCP are real.
            bot=web.sessions[b["X-Session"]].bot
            bot.use_model=True
            async def candidate(text,transport=None,*,model_override=None,telemetry=None):
                if model_override=="primary":
                    raise ProviderUnavailable("provider_server",503)
                return Plan(diet="veg")
            import os
            with patch.dict(os.environ,{"GENIE_MODEL":"primary","TWIGGY_MODEL_BACKUPS":"backup"}),patch(
                    "twiggy_genie.planner.model_plan",AsyncMock(side_effect=candidate)):
                response=(await client.post("/chat",headers=b,json={"text":"veg under 300"})).raise_for_status()
                assert not any("problem" in json.loads(x) for x in response.text.splitlines())
            backup=await report(b)
            assert backup["backup_turns"]==1 and backup["model_candidate_outcomes"]=={"provider_server":1,"schema_valid":1}
            assert (await report(a))==stats
            from twiggy_auth import store
            store.logout(web.sessions[b["X-Session"]].token)
            assert (await client.post("/account/analytics",headers=b)).status_code==401
            assert (await client.post("/account/trace",headers=b)).status_code==401
            assert not any(k in json.dumps(stats) for k in ("peanut",creds["username"],creds["password"],data["order"]))
            # A new sign-in is a distinct session even for the same account.
            again=(await client.post("/account/login",json=creds)).raise_for_status().json()
            assert again["analytics"]["turns"]==0
            (await client.post("/account/logout",headers=a)).raise_for_status()
            assert (await client.post("/account/analytics",headers=a)).status_code==401
            assert (await client.post("/account/trace",headers=a)).status_code==401
            print("PASS: actual stream tool count, measured latency, one observed receipt despite repeated confirmation, session isolation and logout")
            print("Sample:",stats["turns"],"turns,",stats["tool_calls"],"calls,",stats["simulated_orders_observed"],"observed order")


if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("ANALYTICS_CHECK_OK")
