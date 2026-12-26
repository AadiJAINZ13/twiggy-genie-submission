"""Test the real deployment ASGI entrypoint on an ephemeral loopback port."""
import asyncio
import json
import logging
import os
from pathlib import Path
import secrets
import socket
from tempfile import TemporaryDirectory
from time import perf_counter
import httpx
import uvicorn


async def exercise(url):
    async with httpx.AsyncClient(base_url=url,trust_env=False,timeout=20) as client:
        health=await client.get("/health")
        assert health.json()["status"]=="healthy"
        assert health.headers["x-frame-options"]=="DENY"
        assert (await client.post("/auth/login",content=b"x"*65537)).status_code==413
        page=(await client.get("/account")).raise_for_status()
        assert "text/html" in page.headers["content-type"]
        assert (await client.get("/account-ui.js")).status_code==200
        assert (await client.get("/account-theme.css")).status_code==200
        assert (await client.get("/mode")).json()=={"llm":False}
        assert (await client.post("/mcp")).status_code==401
        assert (await client.post("/account/login",json={})).status_code==403
        client.headers.update({"Origin":url,"X-Genie":"1"})
        profile=dict(city="Bengaluru",diet="veg",allergens=["peanut"],budget=299)
        credentials=dict(username="smoke_"+secrets.token_hex(4),password=secrets.token_urlsafe(24))
        assert (await client.post("/account/register",json=dict(credentials,profile=profile))).status_code==201
        login=(await client.post("/account/login",json=credentials)).raise_for_status().json()
        assert "access_token" not in login
        headers={"X-Session":login["session"]}
        async def turn(text):
            start=perf_counter()
            response=(await client.post("/chat",headers=headers,json={"text":text})).raise_for_status()
            events=[json.loads(line) for line in response.text.splitlines()]
            assert not any("problem" in event for event in events)
            print(f"Local turn {text.split()[0]}: {(perf_counter()-start)*1000:.1f} ms")
            return events
        search=await turn("spicy veg under 300 within 30 minutes no peanuts")
        choices=next(e["choices"] for e in search if e.get("choices"))
        assert len(choices)==4
        assert all(d["subtotal_inr"]<=299 and d["eta_minutes"]<=30 and "peanut" not in d["allergens"] for d in choices)
        assert (await turn("add 1"))[-1]["cart"]["items"]
        assert (await turn("preview"))[-1]["quote"]
        receipt=(await turn("confirm"))[-1]
        assert receipt["order"] and not receipt["cart"]["items"]
        (await client.post("/account/logout",headers=headers)).raise_for_status()
        assert (await client.post("/chat",headers=headers,json={"text":"cart"})).status_code==401
        print("PASS: actual ASGI entrypoint, health, account, origin check, authenticated MCP, simulated checkout and logout")


async def main():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    logging.getLogger("mcp").setLevel(logging.WARNING)
    with TemporaryDirectory() as temp,socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        # Explicit values override .env. No external calls, no existing user database.
        os.environ.update(PORT=str(port),GENIE_USE_LLM="0",TWIGGY_PUBLIC_ORIGIN="",
                          GENIE_API_KEY="",TWIGGY_USER_DB=str(Path(temp)/"users.sqlite3"))
        from main import app
        server=uvicorn.Server(uvicorn.Config(app,log_level="warning",access_log=False))
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            for _ in range(200):
                if server.started: break
                if task.done():
                    await task
                    raise RuntimeError("Server stopped before ready")
                await asyncio.sleep(.05)
            else:
                raise RuntimeError("Startup timed out")
            await exercise(f"http://127.0.0.1:{port}")
        finally:
            server.should_exit=True
            await task
    print("DEPLOYMENT_SMOKE_OK")


if __name__=="__main__":
    asyncio.run(main())
