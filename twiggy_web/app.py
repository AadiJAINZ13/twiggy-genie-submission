"""Local Genie web client for Step 6. The browser never receives a commerce token."""
import asyncio
from contextlib import suppress
import json
import os
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from anyio import CancelScope
from twiggy_concurrency.limits import Admission, configured_limit
from twiggy_security.http import BoundedHTTP
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from twiggy_analytics.instrument import LiveGenie
from twiggy_analytics.metrics import Metrics
from twiggy_mcp.check import connect

HERE = Path(__file__).resolve().parent
load_dotenv(HERE.parent / ".env")
BACKEND = "http://127.0.0.1:8004"
LLM = os.getenv("GENIE_USE_LLM","0") == "1"
app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost"])


@dataclass
class Conversation:
    token: str
    bot: LiveGenie
    expires: float
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    metrics: Metrics = field(default_factory=Metrics)


sessions: dict[str,Conversation] = {}
chat_admission = Admission(configured_limit("TWIGGY_MAX_ACTIVE_CHATS", 8, 30))
login_admission = Admission(30)


def session_slot():
    for key, old in list(sessions.items()):
        if old.expires <= time.monotonic() and not old.lock.locked():
            sessions.pop(key, None)
    # Include pending logins, not just sessions already established.
    return login_admission.reserve(occupied=len(sessions))


class ReservedStream(StreamingResponse):
    """Release admission even when the response fails before its first chunk."""
    def __init__(self, *args, release, **kwargs):
        super().__init__(*args, **kwargs)
        self.release = release

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            with CancelScope(shield=True):
                try:
                    await self.body_iterator.aclose()
                finally:
                    self.release()



@app.middleware("http")
async def safe_local(request:Request,call_next):
    if request.method=="POST" and (request.headers.get("origin")!=(os.getenv("TWIGGY_PUBLIC_ORIGIN") or str(request.base_url).rstrip("/"))
                                  or request.headers.get("x-genie")!="1"):
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail":"Use the local Genie page"},403)
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    return response


app.add_middleware(BoundedHTTP, require_typed_body=True)


@app.get("/")
async def home():
    return FileResponse(HERE/"index.html")


@app.get("/ui.js")
async def script():
    return FileResponse(HERE/"ui.js",media_type="text/javascript")


@app.get("/mode")
async def mode():
    return {"llm":LLM}


@app.post("/start")
async def start():
    with session_slot():
        credentials=dict(username="demo_"+secrets.token_hex(8),password=secrets.token_urlsafe(24))
        profile=dict(city="Bengaluru",diet="veg",allergens=["peanut"],budget=None)
        try:
            async with httpx.AsyncClient(base_url=BACKEND,trust_env=False,timeout=10) as client:
                created=await client.post("/auth/register",json=dict(credentials,profile=profile))
                created.raise_for_status()
                login=await client.post("/auth/login",json=credentials)
                login.raise_for_status()
                data=login.json()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code==429:
                raise HTTPException(429,"Too many demo sessions. Wait 60 seconds.") from None
            raise HTTPException(502,"Step 6 login failed") from None
        except (httpx.HTTPError,ValueError):
            raise HTTPException(503,"Start the Step 6 server on port 8004 first.") from None
        sid=secrets.token_urlsafe(32)
        sessions[sid]=Conversation(data["access_token"],LiveGenie(None,12.9716,77.5946,LLM),
                                     time.monotonic()+data["expires_in"]-5)
        return {"session":sid}


class Turn(BaseModel):
    model_config=ConfigDict(extra="forbid")
    text: str=Field(min_length=1,max_length=600)


def view_quote(quote):
    if quote is None:
        return None
    return {k:quote[k] for k in ("total_inr","eta_minutes","restaurant_id","expires_at_unix","delivery")}


async def run_turn(session,text,queue):
    bot=session.bot
    bot.events=queue
    bot.turn_timings=[]
    bot.dropped_attempts=0
    started=time.perf_counter()
    previous_order=bot.order_id
    started_turn=False
    interrupted=True
    no_matches=False
    cart_event=None
    try:
        async with asyncio.timeout(45):
            async with connect(BACKEND+"/mcp",session.token) as client:
                bot.client=client
                started_turn=True
                answer=await bot.turn(text)
                no_matches=answer.startswith("No matching dish")
                options=bot.options if answer.startswith("Search:") else []
                if options:
                    answer=f"Showing {len(options)} matches. Check the listed allergens before selecting."
                    if bot.planner_mode=="local_fallback":
                        answer="Local fallback — review every extracted filter before adding. Re-enter your request if a preference is missing."
                    if bot.alternative_mode:
                        target="dish name" if bot.filters.get("q") else "cuisine filter"
                        answer=f"Showing {len(options)} alternative dishes. Only the {target} was broadened; all other limits retained. Alternatives are not exact matches."
                    if bot.last_recommendation_mode in ("feedback","feedback_cold_start") and bot.recommend_mode=="feedback":
                        answer += " Ranked using your explicit feedback." if bot.last_recommendation_mode=="feedback" else " No feedback yet; catalogue ratings only."
                    elif options[0].get("recommendation_reasons"):
                        answer += (" Ranked using your recent simulated orders." if bot.last_recommendation_mode=="personalized"
                                   else " Ranked by catalogue rating; no order history used.")
                if bot.planner_mode=="live_backup" and options:
                    answer += " Backup AI model used; review the extracted filters."
                meals=bot.meals if answer.startswith("Group meal options:") else []
                if meals:
                    answer="Choose a group meal to add. One catalogue serving per guest; menu tags are not an allergy guarantee."
                cart_options=[{k:x[k] for k in ("restaurant_name","total_inr")} for x in bot.cart_offer[1]] if bot.cart_offer and answer.startswith("Cart alternatives") else []
                queue.put_nowait({"answer":answer,"choices":options,"filters":bot.filters if options else {},
                                  "agent_route":bot.router.last_route,"model_route":bot.model_route,"recovery_pending":bool(bot.recovery_quote),"read_retries":bot.read_retries,"decision":bot.decision_report,"cart_options":cart_options,"meals":meals,"offer_alternatives":bot.alternative_ready and bool(bot.filters.get("q")),"offer_other_cuisines":bot.alternative_ready and not bot.filters.get("q") and bool(bot.filters.get("cuisine")),"alternative_mode":bot.alternative_mode and bool(options)})
                cart=await bot.call("get_cart")
                cart_event={"cart":cart,"quote":view_quote(bot.quote),"second":bot.second,
                            "order":bot.order_id,"recovery_pending":bool(bot.recovery_quote),"group":bool(bot.remembered and "quantity" not in bot.filters)}
            interrupted=False
    except Exception:
        queue.put_nowait({"problem":"Connection interrupted. Check the cart or recover checkout before retrying.","recovery_pending":bool(bot.recovery_quote)})
    finally:
        bot.client=None
        session.metrics.record(elapsed_ms=(time.perf_counter()-started)*1000,tools=bot.turn_timings,
            planner=bot.planner_mode if started_turn else "not_used",
            model_route=bot.model_route if started_turn else {},
            provider_error=started_turn and bool(bot.provider_issue),interrupted=interrupted,
            no_matches=no_matches,new_order=bool(bot.order_id and bot.order_id!=previous_order),
            route=bot.router.last_route if started_turn else "not_started",
            read_retries=bot.read_retries if started_turn else 0,
            recovery_pending=bool(bot.recovery_quote),dropped_attempts=bot.dropped_attempts)
        bot.turn_timings=[]
        summary=session.metrics.snapshot()
        queue.put_nowait({**(cart_event or {}),"analytics":summary})
        queue.put_nowait(None)


@app.post("/chat")
async def chat(body:Turn,x_session:str=Header("")):
    session=sessions.get(x_session)
    if not session or time.monotonic()>=session.expires:
        raise HTTPException(401,"Demo expired. Reload for a new demo.")
    if session.lock.locked():
        raise HTTPException(409,"Wait for the previous request.")
    reservation = chat_admission.reserve()
    reservation.__enter__()
    try:
        await session.lock.acquire()
    except BaseException:
        reservation.__exit__(None, None, None)
        raise

    released = False

    def release():
        nonlocal released
        if released:
            return
        released = True
        session.lock.release()
        reservation.__exit__(None, None, None)

    async def events():
        queue=asyncio.Queue()
        task=asyncio.create_task(run_turn(session,body.text,queue))
        try:
            while True:
                item=await queue.get()
                if item is None:
                    break
                yield json.dumps(item)+"\n"
        finally:
            with CancelScope(shield=True):
                try:
                    if not task.done():
                        task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
                finally:
                    # Finish the turn before the terminal response frame is sent.
                    # The response-level fallback also handles an unstarted iterator.
                    release()

    try:
        return ReservedStream(events(), release=release, media_type="application/x-ndjson",
                              headers={"X-Accel-Buffering":"no"})
    except BaseException:
        release()
        raise
