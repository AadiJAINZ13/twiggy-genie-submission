"""Real loopback MCP plus authenticated web NDJSON; no browser/provider."""
import asyncio,json
from unittest.mock import patch
import httpx
from twiggy_mcp import check
from twiggy_web import app as web

async def exercise(url):
    origin="http://127.0.0.1:8005"
    with patch.object(web,"BACKEND",url),patch.object(web,"LLM",False):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=web.app),base_url=origin,headers={"Origin":origin,"X-Genie":"1"}) as http:
            one=(await http.post("/start")).raise_for_status().json()["session"]
            two=(await http.post("/start")).raise_for_status().json()["session"]
            async def turn(text,sid=one):
                res=await http.post("/chat",headers={"X-Session":sid},json={"text":text})
                events=[json.loads(l) for l in res.raise_for_status().text.splitlines()]
                assert not any("problem" in x for x in events),events
                return next(x for x in events if "answer" in x)
            first=await turn("graph nashta | veg | under 300 | within 30 minutes")
            assert first["decision"]["kind"]=="graph" and first["choices"] and first["choices"][0]["graph_paths"]
            assert (await turn("cart",two))["decision"] is None
            await turn("new search")
            p=await turn("pareto | veg | under 300 | within 30 minutes")
            assert p["decision"]["kind"]=="pareto" and p["choices"][0]["pareto_labels"]
            await turn("new search")
            s=await turn("veg under 300 within 30 minutes")
            assert s["decision"]["kind"]=="literal" and s["choices"]
            w=await turn("what if budget 500 | eta 40 | quantity 2")
            assert w["decision"]["kind"]=="what_if" and len(w["decision"]["comparisons"])==3 and not w["choices"]
            await turn("new search")
            await turn("veg under 2")
            n=await turn("negotiate")
            assert n["decision"]["kind"]=="negotiation" and n["decision"]["proposals"] and not n["choices"]
            assert (await turn("cart"))["decision"] is None
            print("PASS: graph, Pareto, what-if, negotiation decision payloads and per-turn/session isolation")

if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("INSPECTOR_CHECK_OK")
