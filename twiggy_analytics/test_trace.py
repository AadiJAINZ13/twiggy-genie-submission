"""Offline observability tests: no provider, no account or database required."""
import asyncio
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock
import httpx
from twiggy_analytics.metrics import Metrics
from twiggy_analytics.instrument import LiveGenie
from twiggy_genie.model_router import routed_plan
from twiggy_genie.planner import Plan, COOLDOWNS, ProviderUnavailable, Blocked


def record(m, **kw):
    defaults=dict(elapsed_ms=100,tools=[],planner="not_used",model_route={},
                  provider_error=False,interrupted=False,no_matches=False,new_order=False)
    m.record(**(defaults|kw))


class TraceTests(unittest.TestCase):
    def test_private_fields_never_exported(self):
        m=Metrics()
        record(m,route="private-route",tools=[("get_cart","done",10),("secret-tool","done",1)],
               model_route={"attempts":[{"model":"secret-model","outcome":"schema_valid",
                   "request_started":True,"total_tokens":42,"prompt":"private prompt","provider_response":"secret-response"}]},
               read_retries=2,recovery_pending=True)
        report=m.trace_export()
        payload=json.dumps(report,allow_nan=False)
        for secret in ("private-route","secret-tool","secret-model","private prompt","secret-response"):
            self.assertNotIn(secret,payload)
        self.assertEqual(report["summary"]["reported_total_tokens"],42)
        self.assertEqual(report["summary"]["read_retries"],2)
        self.assertEqual(report["turns"][0]["tool_attempts"][0]["tool"],"get_cart")
        self.assertEqual(report["turns"][0]["route"],"not_started")
        self.assertEqual(Metrics().trace_export()["turns"],[])
        report["turns"][0]["model_attempts"][0]["total_tokens"]=999
        self.assertEqual(m.trace_export()["summary"]["reported_total_tokens"],42)

    def test_missing_usage_and_invalid_numbers(self):
        m=Metrics()
        record(m,elapsed_ms=float("nan"), model_route={"attempts":[
            {"outcome":"timeout","request_started":True,"total_tokens":True,"duration_ms":float("inf")},
            {"outcome":"schema_valid","request_started":True,"total_tokens":25}]})
        s=m.snapshot()
        self.assertEqual(s["model_requests_started"],2)
        self.assertFalse(s["token_usage_complete"])
        self.assertEqual(s["reported_total_tokens"],25)
        self.assertEqual(s["model_requests_with_total_tokens"],1)
        json.dumps(m.trace_export(),allow_nan=False)
        self.assertIsNone(Metrics().snapshot()["reported_total_tokens"])

    def test_no_usage_does_not_count_as_zero(self):
        m=Metrics()
        record(m,model_route={"attempts":[{"outcome":"rate_limit_cooldown","request_started":False},
                                        {"outcome":"schema_valid","request_started":True}]})
        self.assertIsNone(m.snapshot()["reported_total_tokens"])
        self.assertEqual(m.snapshot()["model_requests_started"],1)
        self.assertFalse(m.snapshot()["token_usage_complete"])

    def test_bounds_and_sequence(self):
        m=Metrics()
        for _ in range(101):
            record(m,tools=[("get_cart","done",1)]*70,dropped_attempts=2)
        trace=m.trace_export()
        self.assertEqual(len(trace["turns"]),100)
        self.assertEqual(trace["turns"][0]["turn"],2)
        self.assertEqual(trace["turns"][-1]["turn"],101)
        self.assertEqual(len(trace["turns"][0]["tool_attempts"]),64)
        self.assertEqual(trace["summary"]["dropped_tool_attempts"],800)

    def test_zero_reported_is_distinct_from_missing(self):
        m=Metrics();record(m,model_route={"attempts":[{"outcome":"schema_valid","request_started":True,"total_tokens":0}]})
        self.assertEqual(m.snapshot()["reported_total_tokens"],0)
        self.assertTrue(m.snapshot()["token_usage_complete"])


class InstrumentTests(unittest.IsolatedAsyncioTestCase):
    async def test_actual_read_retry_count(self):
        client=SimpleNamespace(call_tool=AsyncMock(side_effect=[
            SimpleNamespace(isError=True,structuredContent={"status":503}),
            SimpleNamespace(isError=False,structuredContent={"items":[]})]))
        bot=LiveGenie(client,0,0);bot.events=asyncio.Queue();bot.turn_timings=[]
        with patch("twiggy_recovery.policy.RETRY_DELAY",0):
            self.assertEqual(await bot.call("get_cart"),{"items":[]})
        self.assertEqual(client.call_tool.await_count,2)
        self.assertEqual(bot.read_retries,1)
        self.assertEqual([s for _,s,_ in bot.turn_timings],["failed","done"])
        self.assertEqual([bot.events.get_nowait()["state"] for _ in range(4)],["running","failed","running","done"])

    async def test_rejected_route_not_an_attempt(self):
        bot=LiveGenie(None,0,0);bot.events=asyncio.Queue();bot.turn_timings=[]
        with self.assertRaises(Blocked):
            await bot.call("place_order")
        self.assertTrue(bot.events.empty())
        self.assertEqual(bot.turn_timings,[])

    async def test_cancelled_attempt_recorded(self):
        async def cancelled(*args):
            raise asyncio.CancelledError
        bot=LiveGenie(SimpleNamespace(call_tool=cancelled),0,0)
        bot.events=asyncio.Queue();bot.turn_timings=[]
        with self.assertRaises(asyncio.CancelledError):
            await bot.call("get_cart")
        self.assertEqual(bot.turn_timings[0][1],"failed")

    async def test_attempt_buffer_limit(self):
        bot=LiveGenie(SimpleNamespace(call_tool=AsyncMock(return_value=SimpleNamespace(isError=False,structuredContent={}))),0,0)
        bot.events=asyncio.Queue();bot.turn_timings=[]
        for _ in range(65):
            await bot.call("get_cart")
        self.assertEqual(len(bot.turn_timings),64)
        self.assertEqual(bot.dropped_attempts,1)


class ProviderTraceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        env=patch.dict(os.environ,{"GENIE_CHAT_URL":"https://provider.invalid/chat","GENIE_API_KEY":"secret",
                                   "GENIE_MODEL":"primary","TWIGGY_MODEL_BACKUPS":"backup"})
        env.start();self.addCleanup(env.stop);COOLDOWNS.clear();self.addCleanup(COOLDOWNS.clear)
    async def test_failover_actual_request_and_usage(self):
        def respond(req):
            if json.loads(req.content)["model"]=="primary":
                return httpx.Response(503)
            return httpx.Response(200,json={"choices":[{"message":{"content":Plan().model_dump_json()}}],
                                            "usage":{"prompt_tokens":10,"completion_tokens":5,"total_tokens":15}})
        report={};await routed_plan("veg",report,httpx.MockTransport(respond))
        m=Metrics();record(m,model_route=report)
        self.assertEqual(m.snapshot()["model_requests_started"],2)
        self.assertEqual(m.snapshot()["reported_total_tokens"],15)
        self.assertFalse(m.snapshot()["token_usage_complete"])
        self.assertEqual([a["slot"] for a in m.trace_export()["turns"][0]["model_attempts"]],["primary","backup"])

    async def test_cooldown_not_request(self):
        def respond(req):
            return httpx.Response(429,headers={"Retry-After":"60"}) if json.loads(req.content)["model"]=="primary" else httpx.Response(200,json={"choices":[{"message":{"content":Plan().model_dump_json()}}]})
        t=httpx.MockTransport(respond)
        await routed_plan("veg",{},t)
        r={};await routed_plan("veg",r,t)
        self.assertIs(r["attempts"][0]["request_started"],False)
        self.assertIs(r["attempts"][1]["request_started"],True)

    async def test_invalid_config_no_request(self):
        with patch.dict(os.environ,{"GENIE_API_KEY":""}):
            r={}
            with self.assertRaises(ProviderUnavailable):
                await routed_plan("veg",r)
            self.assertFalse(r["attempts"][0]["request_started"])
