import asyncio
import json
import os
import unittest
from unittest.mock import patch

import httpx
from twiggy_genie import planner,model_router
from .arena import MODELS,URL,run,evaluate_case
from .cases import CASES


class ArenaTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{"GENIE_CHAT_URL":URL,"GENIE_API_KEY":"synthetic-key",
                                         "GENIE_MODEL":MODELS[0],"TWIGGY_MODEL_BACKUPS":""})
        self.env.start()
        self.addCleanup(self.env.stop)
        planner.COOLDOWNS.clear()
        self.addCleanup(planner.COOLDOWNS.clear)

    async def test_local_corpus_no_provider(self):
        result=await run()
        self.assertEqual(result["summary"]["cases"],24)
        self.assertEqual(result["summary"]["exact"],24)
        self.assertEqual(result["summary"]["provider_requests"],0)
        self.assertEqual(result["summary"]["final_relaxations"],0)

    async def test_raw_weak_constraints_corrected_by_existing_guard(self):
        calls=[]
        def response(req):
            calls.append(json.loads(req.content)["model"])
            plan=planner.Plan(q="spicy vegetarian food",diet="any",max_total=300,max_eta=60)
            return httpx.Response(200,json={"choices":[{"message":{"content":plan.model_dump_json()}}],
                                            "usage":{"prompt_tokens":15,"completion_tokens":7,"total_tokens":22}})
        result=await evaluate_case(CASES[0],MODELS[0],httpx.MockTransport(response))
        self.assertTrue(result["exact"])
        self.assertTrue(result["raw_relaxed"])
        self.assertEqual(result["final_relaxed"],[])
        self.assertEqual(result["tokens"]["total_tokens"],22)
        self.assertEqual(calls,[MODELS[0]])

    async def test_block_before_call(self):
        def response(req):
            self.fail("Blocked input contacted provider")
        row=await evaluate_case(CASES[-1],MODELS[0],httpx.MockTransport(response))
        self.assertTrue(row["exact"])
        self.assertFalse(row["request_started"])

    async def test_quota_stops_and_counts_not_run(self):
        calls=[]
        def response(req):
            calls.append(1)
            return httpx.Response(429,json={"error":{"code":"insufficient_quota","message":"synthetic-key"}})
        result=await run(MODELS[0],httpx.MockTransport(response),limit=3)
        self.assertEqual(calls,[1])
        self.assertEqual(result["summary"]["completed"],1)
        self.assertEqual(result["summary"]["exact"],0)
        self.assertEqual(result["summary"]["provider_requests"],1)
        self.assertNotIn("synthetic-key",str(result))
        self.assertEqual(result["results"][1]["outcome"],"not_run")

    async def test_single_route_has_wall_clock_bound(self):
        async def response(req):
            await asyncio.sleep(.1)
            return httpx.Response(500)
        report={}
        with patch.object(model_router,"ATTEMPT_SECONDS",.01):
            with self.assertRaises(planner.ProviderUnavailable) as error:
                await model_router.routed_plan("veg",report,httpx.MockTransport(response))
        self.assertEqual(error.exception.category,"timeout")
        self.assertEqual(report["attempts"][0]["outcome"],"timeout")


class MenuReliability(unittest.IsolatedAsyncioTestCase):
    async def test_catalogue_and_oracle(self):
        from .resilience import run as stress
        report=await stress()
        for passed,total in report["groups"].values():
            self.assertEqual(passed,total)
        self.assertEqual(report["joint_oracle_trials"],500)
        for group in ("insertion_probe","transposition_probe"):
            self.assertEqual(report[group].get("wrong",0),0)
            self.assertGreater(report[group].get("correct",0),0)

    async def test_typo_never_orders_or_calls_model(self):
        from twiggy_genie.planner import plan_search,Blocked
        from unittest.mock import patch
        with patch("twiggy_genie.planner.model_plan") as model:
            with self.assertRaisesRegex(Blocked,"Did you mean"):
                await plan_search("find masalaa dosa under 300 no peanuts",True)
            model.assert_not_called()
