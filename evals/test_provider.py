import os
import unittest
from unittest.mock import patch,AsyncMock
import httpx
from twiggy_genie.planner import model_plan, ProviderUnavailable, COOLDOWNS
from twiggy_genie.agent import Genie


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        COOLDOWNS.clear()
        self.env=patch.dict(os.environ,{"GENIE_CHAT_URL":"https://provider.invalid/chat",
            "GENIE_API_KEY":"test-secret","GENIE_MODEL":"mock"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(COOLDOWNS.clear)

    async def test_rate_limit_cooldown_and_no_secret(self):
        count=0
        def server(req):
            nonlocal count
            count+=1
            return httpx.Response(429,headers={"Retry-After":"60"},json={"error":{"code":"rate_limit_exceeded","message":"test-secret"}})
        transport=httpx.MockTransport(server)
        for category in ("rate_limit","rate_limit_cooldown"):
            with self.assertRaises(ProviderUnavailable) as cm:
                await model_plan("veg",transport)
            self.assertEqual(cm.exception.category,category)
            self.assertEqual(cm.exception.status,429)
            self.assertNotIn("test-secret",str(cm.exception))
        self.assertEqual(count,1)

    async def test_error_classes_and_strict_schema(self):
        cases=[(401,{"error":{"code":"invalid_api_key"}},"auth"),
               (400,{"error":{"code":"json_validate_failed"}},"provider_rejected"),
               (503,{},"provider_server"),
               (200,{"choices":[{"message":{"content":"bad"}}]},"invalid_json_or_envelope"),
               (200,{"choices":[{"message":{"content":'{"quantity":"2"}'}}]},"invalid_schema"),
               (200,{"choices":[{"message":{"content":'{"checkout":true}'}}]},"invalid_schema")]
        for status,body,category in cases:
            t=httpx.MockTransport(lambda _:httpx.Response(status,json=body))
            with self.subTest(category=category),self.assertRaises(ProviderUnavailable) as cm:
                await model_plan("veg",t)
            self.assertEqual(cm.exception.category,category)
        t=httpx.MockTransport(lambda _:httpx.Response(200,json={"choices":[{"message":{"content":'{"q":null,"diet":"veg"}'}}]}))
        self.assertEqual((await model_plan("veg",t)).q,"")

    async def test_explicit_local_fallback_only(self):
        g=Genie(None,12.9716,77.5946,use_model=True)
        g.call=AsyncMock(return_value={"items":[]})
        with patch("twiggy_genie.planner.model_plan",AsyncMock(side_effect=ProviderUnavailable("rate_limit",429))):
            first=await g.turn("spicy veg under 300 within 30 minutes no peanuts")
            self.assertIn("retry local",first)
            self.assertEqual(g.provider_issue["status"],429)
            g.call.assert_not_awaited()
            await g.turn("retry local")
            self.assertEqual(g.planner_mode,"local_fallback")
            args=g.call.await_args.kwargs
            self.assertEqual((args["max_total"],args["max_eta"],args["diet"],args["exclude"]),(299,30,"veg",["peanut"]))
            self.assertIsNone(g.order_id)

    async def test_no_fallback_for_unsupported_or_stale(self):
        g=Genie(None,12.9716,77.5946,use_model=True)
        g.call=AsyncMock(return_value={"items":[]})
        with patch("twiggy_genie.planner.model_plan",AsyncMock(side_effect=ProviderUnavailable("network"))):
            await g.turn("veg without sesame")
            self.assertIsNone(g.pending_local)
            await g.turn("retry local")
            g.call.assert_not_awaited()
            await g.turn("veg under 300")
            self.assertIsNotNone(g.pending_local)
            await g.turn("new search")
            await g.turn("retry local")
            g.call.assert_not_awaited()


class StructuredProviderTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        import json
        from twiggy_genie.planner import Plan
        self.plan=Plan(diet="veg",exclude=["peanut"],max_total=299,max_eta=30,min_spice=4)
        self.env=patch.dict(os.environ,{"GENIE_CHAT_URL":"https://api.groq.com/openai/v1/chat/completions",
            "GENIE_API_KEY":"test-secret","GENIE_MODEL":"openai/gpt-oss-120b"})
        self.env.start()
        self.addCleanup(self.env.stop)
        COOLDOWNS.clear()
        self.addCleanup(COOLDOWNS.clear)

    async def test_strict_groq_schema_and_non_groq_compatibility(self):
        import json
        from twiggy_genie.planner import Plan,planner_response_format
        def respond(req):
            fmt=json.loads(req.content)["response_format"]
            self.assertEqual(fmt["type"],"json_schema")
            self.assertIs(fmt["json_schema"]["strict"],True)
            schema=fmt["json_schema"]["schema"]
            self.assertEqual(set(schema["required"]),set(Plan.model_fields))
            self.assertEqual(set(schema["properties"]),set(Plan.model_fields))
            self.assertIs(schema["additionalProperties"],False)
            return httpx.Response(200,json={"choices":[{"message":{"content":self.plan.model_dump_json()}}]})
        for model in ("openai/gpt-oss-120b","openai/gpt-oss-20b"):
            os.environ["GENIE_MODEL"]=model
            self.assertEqual(await model_plan("veg under 300",httpx.MockTransport(respond)),self.plan)
        self.assertEqual(planner_response_format("https://provider.invalid/chat","openai/gpt-oss-120b"),{"type":"json_object"})
        self.assertEqual(planner_response_format(os.environ["GENIE_CHAT_URL"],"other"),{"type":"json_object"})

    async def test_strict_validation_no_missing_fields_or_null_clarify(self):
        import json
        base=self.plan.model_dump()
        incomplete=dict(base);incomplete.pop("clarify")
        for obj in (incomplete,dict(base,clarify=None),dict(base,quantity="1"),dict(base,max_total=-1),dict(base,place_order=True)):
            transport=httpx.MockTransport(lambda _:httpx.Response(200,json={"choices":[{"message":{"content":json.dumps(obj)}}]}))
            with self.assertRaises(ProviderUnavailable) as cm:
                await model_plan("veg",transport)
            self.assertEqual(cm.exception.category,"invalid_schema")

    async def test_genuine_clarification_is_not_deleted_or_sent_to_mcp(self):
        from twiggy_genie.planner import Plan
        g=Genie(None,12.9716,77.5946,use_model=True)
        g.call=AsyncMock()
        with patch("twiggy_genie.planner.model_plan",AsyncMock(return_value=Plan(clarify="Which dish or cuisine?"))):
            result=await g.turn("find something tasty")
        self.assertIn("Which dish or cuisine?",result)
        g.call.assert_not_awaited()
        self.assertIsNone(g.order_id)

    async def test_probe_mismatch_diagnostic_only_and_valid_candidate(self):
        from step11 import launch
        from twiggy_genie.planner import Plan
        client=AsyncMock()
        client.__aenter__.return_value=client
        client.get.return_value=httpx.Response(200,json={"data":[{"id":"openai/gpt-oss-120b"},{"id":"openai/gpt-oss-20b"}]})
        bad=self.plan.model_copy(update={"clarify":"Which dish?"})
        with patch.object(launch.httpx,"AsyncClient",return_value=client),patch.dict(os.environ,{"TWIGGY_GROQ_MODEL":""}):
            with patch.object(launch,"plan_search",AsyncMock(return_value=bad)):
                with self.assertRaises(SystemExit):
                    await launch.probe()
                status={}
                selected=await launch.probe(evaluation_status=status)
                self.assertEqual(selected,"openai/gpt-oss-120b")
                self.assertFalse(status["passed"])
                self.assertEqual(status["mismatches"],["clarify should be empty"])
            with patch.object(launch,"plan_search",AsyncMock(side_effect=[bad,self.plan])):
                status={}
                self.assertEqual(await launch.probe(evaluation_status=status),"openai/gpt-oss-20b")
                self.assertTrue(status["passed"])
                self.assertEqual(status["mismatches"],[])
