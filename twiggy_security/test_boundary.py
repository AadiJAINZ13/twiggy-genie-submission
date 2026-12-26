"""Deterministic synthetic boundary regressions for Twiggy's own local app."""
import asyncio
import json
import os
import unittest
from unittest.mock import patch, AsyncMock
import httpx
from starlette.responses import JSONResponse
from .http import BoundedHTTP
from .json_boundary import strict_loads, InvalidJSON, MAX_JSON_DEPTH
from twiggy_genie.planner import model_plan, Plan, ProviderUnavailable, COOLDOWNS
from twiggy_genie.agent import Genie


class JSONTests(unittest.TestCase):
    def test_valid_unicode_and_nested_values(self):
        value={"text":"डोसा 🍲","nested":[True,False,None,{"amount":12.5}]}
        self.assertEqual(strict_loads(json.dumps(value,ensure_ascii=False).encode()),value)

    def test_duplicate_fields_any_level(self):
        for raw in ('{"a":1,"a":2}', '{"child":{"x":1,"x":2}}','[{"x":1,"x":2}]'):
            with self.subTest(raw=raw),self.assertRaises(InvalidJSON):
                strict_loads(raw)

    def test_nonfinite_numbers(self):
        for raw in ('NaN','Infinity','-Infinity','1e999','-1e999'):
            with self.subTest(raw=raw),self.assertRaises(InvalidJSON):
                strict_loads(raw)

    def test_depth_bound(self):
        self.assertEqual(strict_loads('['*8+'0'+']'*8),[[[[[[[[0]]]]]]]])
        with self.assertRaises(InvalidJSON):
            strict_loads('['*(MAX_JSON_DEPTH+2)+'0'+']'*(MAX_JSON_DEPTH+2))

    def test_byte_limit_and_invalid_unicode(self):
        for raw in ('"😀"',b'\xff', '"\\ud800"'):
            with self.subTest(raw=repr(raw)),self.assertRaises(InvalidJSON):
                strict_loads(raw,max_bytes=5)
        with self.assertRaises(InvalidJSON):
            strict_loads('"\\ud800"')

    def test_numeric_length_limit_and_redacted_error(self):
        with self.assertRaisesRegex(InvalidJSON, '^Invalid or ambiguous JSON\\.$'):
            strict_loads('{"private synthetic marker":'+'9'*129+'}')


class HTTPBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.calls=[]
        async def target(scope,receive,send):
            self.calls.append((scope["path"],(await receive())["body"]))
            await JSONResponse({"ok":True})(scope,receive,send)
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(
            app=BoundedHTTP(target,require_typed_body=True,body_seconds=.02)),base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

    async def test_valid_typed_and_empty_requests(self):
        self.assertEqual((await self.client.post("/chat",json={"text":"dosa"})).status_code,200)
        self.assertEqual((await self.client.post("/account/logout")).status_code,200)
        self.assertEqual((await self.client.post("/account/menu-ocr",content=b"fixture",headers={"Content-Type":"image/png"})).status_code,200)
        self.assertEqual(len(self.calls),3)

    async def test_duplicate_json_rejected_without_dispatch(self):
        r=await self.client.post("/chat",content=b'{"text":"synthetic","text":"other"}',
                                 headers={"Content-Type":"application/json"})
        self.assertEqual(r.status_code,422)
        self.assertNotIn("synthetic",r.text)
        self.assertEqual(self.calls,[])
        self.assertEqual(r.headers["cache-control"],"no-store")

    async def test_private_header_duplicates_rejected(self):
        for name in ("authorization","x-session","origin","x-genie","content-type"):
            with self.subTest(name=name):
                r=await self.client.post("/account/trace",headers=[(name,"fixture-a"),(name,"fixture-b")])
                self.assertEqual(r.status_code,400)
                self.assertNotIn("fixture",r.text)
        self.assertEqual(self.calls,[])

    async def test_untyped_and_unsupported_body(self):
        for headers in ({},{"Content-Type":"text/plain"},{"Content-Type":"image/png"}):
            r=await self.client.post("/chat",content=b'{"text":"dosa"}',headers=headers)
            self.assertEqual(r.status_code,415)
        self.assertEqual(self.calls,[])

    async def test_json_media_suffix_and_valid_chunked(self):
        async def chunks():
            yield b'{"text":'
            yield b'"dosa"}'
        r=await self.client.post("/chat",content=chunks(),headers={"Content-Type":"application/example+json; charset=utf-8"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(self.calls,[("/chat",b'{"text":"dosa"}')])

    async def test_body_deadline(self):
        async def slow_fixture():
            await asyncio.sleep(.2)
            yield b'{}'
        r=await self.client.post("/chat",content=slow_fixture(),headers={"Content-Type":"application/json"})
        self.assertEqual(r.status_code,408)
        self.assertEqual(self.calls,[])
        self.assertEqual(r.headers["cache-control"],"no-store")

    async def test_reject_conflicting_framing(self):
        r=await self.client.post("/chat",content=b"{}",headers={
            "Content-Type":"application/json","Content-Length":"2","Transfer-Encoding":"chunked"})
        self.assertEqual(r.status_code,400)
        self.assertEqual(self.calls,[])

    async def test_defensive_responses_do_not_echo_body(self):
        for data in (b'{"x":"private-marker"',b'{"x":NaN}',b'{"x":"\\ud800"}'):
            r=await self.client.post("/chat",content=data,headers={"Content-Type":"application/json"})
            self.assertEqual(r.status_code,422)
            self.assertNotIn("private-marker",r.text)
        self.assertEqual(self.calls,[])


class ModelBoundaryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        env=patch.dict(os.environ,{"GENIE_CHAT_URL":"https://provider.invalid/chat","GENIE_API_KEY":"fixture",
                                   "GENIE_MODEL":"primary","TWIGGY_MODEL_BACKUPS":""})
        env.start();self.addCleanup(env.stop);COOLDOWNS.clear();self.addCleanup(COOLDOWNS.clear)

    async def test_valid_model_response_with_usage(self):
        telemetry={}
        t=httpx.MockTransport(lambda req:httpx.Response(200,json={"choices":[{"message":{"content":Plan(diet="veg").model_dump_json()}}],
                                                                  "usage":{"total_tokens":25}}))
        self.assertEqual((await model_plan("veg",t,telemetry=telemetry)).diet,"veg")
        self.assertEqual(telemetry["total_tokens"],25)

    async def test_invalid_plan_payload(self):
        for payload in ('{"q":"dosa","q":"rice"}','{"max_total":NaN}','{"q":"\\ud800"}'):
            t=httpx.MockTransport(lambda req:httpx.Response(200,json={"choices":[{"message":{"content":payload}}]}))
            with self.subTest(payload=payload),self.assertRaises(ProviderUnavailable) as err:
                await model_plan("dosa",t)
            self.assertEqual(err.exception.category,"invalid_json_or_envelope")

    async def test_invalid_provider_envelope(self):
        for raw in (b'{"choices":[],"choices":[]}', b'{"choices":[],"usage":{"total_tokens":0,"total_tokens":1}}',
                    b'['*40+b'0'+b']'*40):
            t=httpx.MockTransport(lambda req:httpx.Response(200,content=raw))
            with self.subTest(raw=raw),self.assertRaises(ProviderUnavailable) as err:
                await model_plan("dosa",t)
            self.assertEqual(err.exception.category,"invalid_json_or_envelope")

    async def test_invalid_provider_cannot_trigger_tools(self):
        t=httpx.MockTransport(lambda req:httpx.Response(200,json={"choices":[{"message":{"content":'{"q":"dosa","q":"rice"}'}}]}))
        async def adapter(text,transport=None,**kwargs):
            return await model_plan(text,t,**kwargs)
        bot=Genie(None,0,0,use_model=True)
        bot.call=AsyncMock()
        with patch("twiggy_genie.planner.model_plan",side_effect=adapter):
            answer=await bot.turn("dosa")
        self.assertIn("retry local",answer)
        self.assertIsNone(bot.order_id)
        bot.call.assert_not_awaited()
