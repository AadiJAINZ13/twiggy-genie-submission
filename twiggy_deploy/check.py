"""Test the actual deployment launcher twice using a disposable persistent DB."""
import json
import os
from pathlib import Path
from contextlib import contextmanager
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import httpx


@contextmanager
def server(env, url, log):
    with log.open("w+",encoding="utf-8") as output:
        proc=subprocess.Popen([sys.executable,"-m","twiggy_deploy.launch"],env=env,stdout=output,stderr=output)
        try:
            with httpx.Client(trust_env=False,timeout=1) as probe:
                for _ in range(600):
                    if proc.poll() is not None:
                        raise RuntimeError("Launcher exited; inspect temporary deployment log")
                    try:
                        if probe.get(url+"/ready").status_code==200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(.05)
                else:
                    raise RuntimeError("Readiness timed out")
            yield
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        output.seek(0)
        assert "DEPLOY_PREFLIGHT_OK" in output.read()


def main():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    with TemporaryDirectory() as temp:
        temp=Path(temp)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        url=f"http://127.0.0.1:{port}"
        env=dict(os.environ,PORT=str(port),GENIE_USE_LLM="0",GENIE_API_KEY="",
                 TWIGGY_PUBLIC_ORIGIN="",TWIGGY_CONTAINER="0",WEB_CONCURRENCY="1",
                 TWIGGY_USER_DB=str(temp/"users.sqlite3"))
        creds=dict(username="deploy_"+secrets.token_hex(4),password=secrets.token_urlsafe(24))
        profile=dict(city="Bengaluru",diet="veg",allergens=["peanut"],budget=299)
        with httpx.Client(base_url=url,trust_env=False,timeout=60,headers={"Origin":url,"X-Genie":"1"}) as http:
            def login():
                return http.post("/account/login",json=creds).raise_for_status().json()
            def turn(sid,text):
                r=http.post("/chat",headers={"X-Session":sid},json={"text":text}).raise_for_status()
                events=[json.loads(line) for line in r.text.splitlines()]
                assert not any("problem" in e for e in events),events
                return events
            with server(env,url,temp/"first.log"):
                assert http.get("/health").json()["status"]=="healthy"
                assert http.get("/ready").json()=={"status":"ready"}
                assert subprocess.run([sys.executable,"-m","twiggy_deploy.health"],env=env).returncode==0
                assert http.post("/mcp").status_code==401
                http.post("/account/register",json=dict(creds,profile=profile)).raise_for_status()
                first=login()
                sid=first["session"]
                invalid=http.post("/chat",headers={"X-Session":sid,"Content-Type":"application/json"},
                                  content=b'{"text":"fixture","text":"other"}')
                assert invalid.status_code==422 and "fixture" not in invalid.text
                trace=http.post("/account/trace",headers={"X-Session":sid}).raise_for_status().json()
                assert trace["turns"]==[]

                turn(sid,"spicy veg under 300 within 30 minutes no peanuts")
                assert turn(sid,"add 1")[-1]["cart"]["items"]
                assert turn(sid,"preview")[-1]["quote"]
                receipt=turn(sid,"confirm")[-1]
                order=receipt["order"]
                assert order and not receipt["cart"]["items"]
                turn(sid,"spicy veg under 300 within 30 minutes no peanuts")
                cart=turn(sid,"add 1")[-1]["cart"]
                assert cart["items"]
                print("PASS: launch preflight, readiness, authenticated checkout and pending cart")
            # Use a fresh HTTP connection after restart.
        with server(env,url,temp/"second.log"):
            with httpx.Client(base_url=url,trust_env=False,timeout=60,headers={"Origin":url,"X-Genie":"1"}) as http:
                assert http.post("/chat",headers={"X-Session":sid},json={"text":"confirm"}).status_code==401
                second=http.post("/account/login",json=creds).raise_for_status().json()
                assert second["user"]["profile"]==profile
                assert second["cart"]["items"]==cart["items"]
                token=http.post("/auth/login",json=creds).raise_for_status().json()["access_token"]
                status=http.get("/orders/"+order,headers={"Authorization":"Bearer "+token}).raise_for_status().json()
                assert status["order_id"]==order and status["status"]=="placed"
                assert http.post("/account/logout",headers={"X-Session":second["session"]}).status_code==200
                print("PASS: restart retains profile/cart/order; stale browser session rejected")
        # Verify backup and restore using disposable state only. The original
        # database is never replaced, and sessions/preview consent are not restored.
        from twiggy_deploy.state_tools import copy_state
        backup=temp/"backup.sqlite3"
        restored=temp/"restored.sqlite3"
        copy_state(Path(env["TWIGGY_USER_DB"]),backup)
        copy_state(backup,restored)
        restored_env={**env,"TWIGGY_USER_DB":str(restored)}
        with server(restored_env,url,temp/"restored.log"):
            with httpx.Client(base_url=url,trust_env=False,timeout=60,headers={"Origin":url,"X-Genie":"1"}) as http:
                assert http.get("/me",headers={"Authorization":"Bearer "+token}).status_code==401
                recovered=http.post("/account/login",json=creds).raise_for_status().json()
                assert recovered["user"]["profile"]==profile
                assert recovered["cart"]["items"]==cart["items"]
                fresh_token=http.post("/auth/login",json=creds).raise_for_status().json()["access_token"]
                status=http.get("/orders/"+order,headers={"Authorization":"Bearer "+fresh_token}).raise_for_status().json()
                assert status["order_id"]==order and status["status"]=="placed"
                assert recovered["analytics"]["turns"]==0
                print("PASS: verified recovery into new state DB; durable data retained, old bearer rejected")
        assert subprocess.run([sys.executable,"-m","twiggy_deploy.health"],env=env).returncode==1
    print("DEPLOYMENT_CHECK_OK")


if __name__=="__main__":
    main()
