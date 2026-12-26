"""Bounded local HTTP/MCP concurrency test; no external provider or existing accounts."""
import asyncio
import json
import logging
import os
from pathlib import Path
import secrets
import socket
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

import httpx
import uvicorn


async def wait_idle(admission, timeout=5):
    """Wait for response cleanup, never ignore leaked reservations."""
    async with asyncio.timeout(timeout):
        while admission.active:
            await asyncio.sleep(.01)


async def exercise(url):
    from twiggy_web import app as web
    from .limits import Admission
    latencies = []
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=30,
                                 headers={"Origin":url,"X-Genie":"1"}) as http:
        async def account(i):
            cred = dict(username=f"load_{i}_"+secrets.token_hex(3),password=secrets.token_urlsafe(24))
            profile = dict(city="Bengaluru",diet="veg",allergens=["peanut"],budget=299)
            (await http.post("/account/register",json=dict(cred,profile=profile))).raise_for_status()
            return (await http.post("/account/login",json=cred)).raise_for_status().json()["session"]

        sessions = await asyncio.gather(*(account(i) for i in range(4)))
        async def request(sid,text):
            return await http.post("/chat",headers={"X-Session":sid},json={"text":text})
        async def turn(sid,text,measure=False):
            started = perf_counter()
            response = (await request(sid,text)).raise_for_status()
            if measure:
                latencies.append((perf_counter()-started)*1000)
            events = [json.loads(line) for line in response.text.splitlines()]
            assert not any("problem" in e for e in events), events
            return events

        # Synchronized stages guarantee overlap; only two slots for overload test.
        with patch.object(web,"chat_admission",Admission(4)):
            start = perf_counter()
            searches = await asyncio.gather(*(turn(s,"spicy veg under 300 within 30 minutes no peanuts",True) for s in sessions))
            assert all(next(e["choices"] for e in r if e.get("choices")) for r in searches)
            # Deliberately leave the fourth cart empty until the other three add.
            additions = await asyncio.gather(*(turn(s,"add 1",True) for s in sessions[:3]),turn(sessions[3],"cart",True))
            assert all(r[-1]["cart"]["items"] for r in additions[:3])
            assert not additions[3][-1]["cart"]["items"]
            await turn(sessions[3],"add 1",True)
            previews = await asyncio.gather(*(turn(s,"preview",True) for s in sessions))
            assert all(r[-1]["quote"]["total_inr"]<=299 for r in previews)
            receipts = await asyncio.gather(*(turn(s,"confirm",True) for s in sessions))
            orders = [r[-1]["order"] for r in receipts]
            assert all(orders) and len(set(orders))==4
            assert all(not r[-1]["cart"]["items"] for r in receipts)
            statuses = await asyncio.gather(*(turn(s,"status",True) for s in sessions))
            for own, response in zip(orders,statuses):
                answer = next(e["answer"] for e in response if "answer" in e)
                assert own in answer and "placed" in answer
                assert not any(other in answer for other in orders if other!=own)
            duration = perf_counter()-start
            await wait_idle(web.chat_admission)
            assert web.chat_admission.active==0 and web.chat_admission.peak>=2
            ordered = sorted(latencies)
            import math,statistics
            print(json.dumps(dict(users=4,successful_turns=len(ordered),unique_simulated_orders=len(orders),
                peak_active=web.chat_admission.peak,p50_ms=round(statistics.median(ordered),1),
                p95_ms=round(ordered[math.ceil(.95*len(ordered))-1],1),
                turns_per_second=round(len(ordered)/duration,2))))
        print("PASS: parallel checkout, cart isolation and private receipts")

        # A bounded read-only soak: 16 real local MCP turns over four
        # distinct disposable accounts. No new checkout or external load.
        with patch.object(web,"chat_admission",Admission(4)):
            soak_start=perf_counter()
            latencies.clear()
            for _ in range(2):
                carts=await asyncio.gather(*(turn(s,"cart",True) for s in sessions))
                for own,response in zip(orders,carts):
                    assert not response[-1]["cart"]["items"]
                    assert response[-1]["order"]==own
                    assert not any(e.get("tool") in ("place_order","add_to_cart","update_cart","clear_cart") for e in response)
                statuses=await asyncio.gather(*(turn(s,"status",True) for s in sessions))
                for own,response in zip(orders,statuses):
                    answer=next(e["answer"] for e in response if "answer" in e)
                    assert own in answer and not any(other in answer for other in orders if other!=own)
                    assert not any(e.get("tool")=="place_order" for e in response)
            await wait_idle(web.chat_admission)
            assert len(latencies)==16 and web.chat_admission.active==0
            ordered=sorted(latencies)
            print(json.dumps(dict(read_only_soak_turns=16,users=4,peak_active=web.chat_admission.peak,
                  p50_ms=round(statistics.median(ordered),1),p95_ms=round(ordered[math.ceil(.95*len(ordered))-1],1),
                  turns_per_second=round(16/(perf_counter()-soak_start),2))))
        print("PASS: bounded read-only session isolation soak")

        real = web.run_turn
        started, release = asyncio.Event(), asyncio.Event()
        count = 0
        async def gated(session,text,queue):
            nonlocal count
            count += 1
            if count==2: started.set()
            await release.wait()
            await real(session,text,queue)
        with patch.object(web,"chat_admission",Admission(2)),patch.object(web,"run_turn",gated):
            pending = [asyncio.create_task(turn(s,"cart")) for s in sessions[:2]]
            try:
                await asyncio.wait_for(started.wait(),10)
                dup=await request(sessions[0],"confirm")
                assert dup.status_code==409
                busy=await request(sessions[2],"confirm")
                assert busy.status_code==429 and busy.headers["Retry-After"]=="3"
                assert web.chat_admission.active==2 and count==2
            finally:
                release.set()
                await asyncio.gather(*pending)
            await wait_idle(web.chat_admission)
            assert web.chat_admission.active==0
            await turn(sessions[2],"cart")
            await wait_idle(web.chat_admission)
            assert web.chat_admission.active==0
        print("PASS: same-session 409, overload 429, no queued checkout, capacity recovery")
        for sid in sessions:
            (await http.post("/account/logout",headers={"X-Session":sid})).raise_for_status()


async def main():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    logging.getLogger("mcp").setLevel(logging.WARNING)
    with TemporaryDirectory() as temp, socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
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
    print("CONCURRENCY_CHECK_OK")


if __name__=="__main__":
    asyncio.run(main())
