"""No external model calls; actual HTTP JSON requests via MockTransport."""
import asyncio
import json
import os
import unittest
from unittest.mock import patch,AsyncMock
import httpx
from twiggy_genie.model_router import routed_plan,candidates
from twiggy_genie.planner import Plan,ProviderUnavailable,COOLDOWNS
from twiggy_genie.agent import Genie

PRIMARY="primary"
BACKUP="backup"
PLAN=Plan(diet="veg",max_total=999,max_eta=99)

def success():
    return httpx.Response(200,json={"choices":[{"message":{"content":PLAN.model_dump_json()}}]})


class ModelRoutingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{"GENIE_CHAT_URL":"https://provider.invalid/chat",
            "GENIE_API_KEY":"test-secret","GENIE_MODEL":PRIMARY,"TWIGGY_MODEL_BACKUPS":BACKUP+",extra"})
        self.env.start()
        self.addCleanup(self.env.stop)
        COOLDOWNS.clear()
        self.addCleanup(COOLDOWNS.clear)

    async def test_primary_valid_no_extra_request(self):
        calls=[]
        def respond(req):
            calls.append(json.loads(req.content)["model"])
            return success()
        report={}
        self.assertEqual(await routed_plan("veg",report,httpx.MockTransport(respond)),PLAN)
        self.assertEqual(calls,[PRIMARY])
        self.assertFalse(report["recovered"])

    async def test_failed_primary_backup_keeps_environment_and_cooldown(self):
        calls=[]
        def respond(req):
            model=json.loads(req.content)["model"];calls.append(model)
            return httpx.Response(429,headers={"Retry-After":"60"}) if model==PRIMARY else success()
        t=httpx.MockTransport(respond)
        reports=[{},{}]
        for report in reports:
            self.assertEqual(await routed_plan("veg",report,t),PLAN)
            self.assertEqual(report["selected_model"],BACKUP)
            self.assertTrue(report["recovered"])
        self.assertEqual(calls,[PRIMARY,BACKUP,BACKUP])
        self.assertEqual(reports[1]["attempts"][0]["outcome"],"rate_limit_cooldown")
        self.assertEqual(os.environ["GENIE_MODEL"],PRIMARY)

    async def test_auth_quota_no_retry(self):
        for status,code in [(401,"invalid_api_key"),(403,"model_permission_blocked"),(429,"insufficient_quota"),(400,"invalid_request_error")]:
            COOLDOWNS.clear();calls=[]
            def respond(req):
                calls.append(json.loads(req.content)["model"])
                return httpx.Response(status,json={"error":{"code":code,"message":"test-secret"}})
            report={}
            with self.assertRaises(ProviderUnavailable) as cm:
                await routed_plan("veg",report,httpx.MockTransport(respond))
            self.assertEqual(calls,[PRIMARY])
            self.assertNotIn("test-secret",str(report)+str(cm.exception))
            if code=="insufficient_quota":
                with self.assertRaises(ProviderUnavailable) as second:
                    await routed_plan("veg",{},httpx.MockTransport(respond))
                self.assertEqual(second.exception.code,"insufficient_quota")
                self.assertEqual(calls,[PRIMARY])

    async def test_invalid_schema_and_failure_bound(self):
        calls=[]
        def respond(req):
            calls.append(json.loads(req.content)["model"])
            return httpx.Response(200,json={"choices":[{"message":{"content":'{"place_order":true}'}}]})
        report={}
        with self.assertRaises(ProviderUnavailable):
            await routed_plan("veg",report,httpx.MockTransport(respond))
        self.assertEqual(calls,[PRIMARY,BACKUP])
        self.assertIsNone(report["selected_model"])
        self.assertEqual(candidates(),[PRIMARY,BACKUP])

    async def test_timeout_bounded(self):
        calls=[]
        async def respond(req):
            model=json.loads(req.content)["model"];calls.append(model)
            if model==PRIMARY:
                await asyncio.sleep(1)
            return success()
        report={}
        with patch("twiggy_genie.model_router.ATTEMPT_SECONDS",0.05):
            await routed_plan("veg",report,httpx.MockTransport(respond))
        self.assertEqual(calls,[PRIMARY,BACKUP])
        self.assertEqual(report["attempts"][0]["outcome"],"timeout")

    async def test_concurrent_reports_not_shared(self):
        async def respond(req):
            data=json.loads(req.content)
            if data["model"]==PRIMARY and data["messages"][-1]["content"]=="fail":
                return httpx.Response(503)
            await asyncio.sleep(0)
            return success()
        a,b={},{}
        t=httpx.MockTransport(respond)
        await asyncio.gather(routed_plan("fail",a,t),routed_plan("ok",b,t))
        self.assertEqual((a["selected_model"],b["selected_model"]),(BACKUP,PRIMARY))
        self.assertEqual(os.environ["GENIE_MODEL"],PRIMARY)

    async def test_guard_and_checkout_invariant(self):
        g=Genie(None,12.9716,77.5946,use_model=True)
        g.call=AsyncMock(return_value={"items":[]})
        async def mock(text,transport=None,*,model_override=None,telemetry=None):
            if model_override==PRIMARY:
                raise ProviderUnavailable("provider_server",503)
            return PLAN.model_copy()
        with patch("twiggy_genie.planner.model_plan",AsyncMock(side_effect=mock)) as model:
            await g.turn("veg without sesame")
            model.assert_not_awaited()
            await g.turn("spicy veg under 300 within 30 minutes no peanuts")
            self.assertEqual(g.planner_mode,"live_backup")
            args=g.call.await_args.kwargs
            self.assertEqual((args["max_total"],args["max_eta"],args["exclude"],args["min_spice"]),(299,30,["peanut"],4))
            self.assertEqual(g.call.await_args.args,("search_dishes",))
            self.assertEqual(model.await_count,2)
            await g.turn("confirm")
            self.assertIsNone(g.order_id)
            self.assertEqual(model.await_count,2)

    async def test_all_fail_requires_explicit_local(self):
        g=Genie(None,12.9716,77.5946,use_model=True)
        g.call=AsyncMock(return_value={"items":[]})
        with patch("twiggy_genie.planner.model_plan",AsyncMock(side_effect=ProviderUnavailable("provider_server",503))) as model:
            answer=await g.turn("veg under 300")
            self.assertIn("retry local",answer)
            self.assertEqual(model.await_count,2)
            g.call.assert_not_awaited()
            await g.turn("retry local")
            self.assertEqual(g.planner_mode,"local_fallback")
            self.assertEqual(g.call.await_args.args,("search_dishes",))
            self.assertEqual(model.await_count,2)
