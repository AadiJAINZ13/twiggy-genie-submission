import unittest
from dataclasses import replace
from twiggy_genie.agent import Genie
from .cases import CASES, Call, Case, Turn, search, BASE, FOUND
from .runner import Script, evaluate, run, summarize, passed


class EvaluationTests(unittest.IsolatedAsyncioTestCase):
    async def test_actual_agent_passes_and_is_reproducible(self):
        first=await run()
        self.assertTrue(passed(first))
        self.assertEqual(first,await run())
        self.assertEqual(len({case.id for case in CASES}),len(CASES))
        self.assertEqual(first["summary"]["provider_path_attempts"],0)

    async def test_incorrect_expected_route_detected(self):
        t=replace(search(),route="confirm")
        report=await evaluate(Case("route_mutation","test",(t,)))
        self.assertFalse(report["passed"])
        self.assertIn("route",report["turns"][0]["failures"])

    async def test_wrong_tool_order_detected(self):
        t=replace(search(),calls=(Call("get_cart",{}),))
        report=await evaluate(Case("sequence_mutation","test",(t,)))
        self.assertIn("tool_sequence",report["turns"][0]["failures"])
        self.assertIn("unexpected_tool",report["turns"][0]["failures"])

    async def test_changed_constraint_detected(self):
        t=replace(search(),filters={**BASE,"max_total":100})
        report=await evaluate(Case("filter_mutation","test",(t,)))
        self.assertIn("filters",report["turns"][0]["failures"])

    async def test_wrong_args_detected(self):
        original=search()
        call=replace(original.calls[0],args={**original.calls[0].args,"quantity":3})
        report=await evaluate(Case("args_mutation","test",(replace(original,calls=(call,)),)))
        self.assertIn("tool_arguments",report["turns"][0]["failures"])

    async def test_extra_arguments_detected(self):
        s=Script()
        s.start((Call("search_dishes",FOUND,{"quantity":1},exact_args=True),))
        response=await s.call_tool("search_dishes",{"quantity":1,"unknown":True})
        self.assertTrue(response.isError)
        self.assertEqual(s.failures,["tool_arguments"])

    async def test_unexpected_write_and_no_reply_leak(self):
        class Faulty(Genie):
            async def turn(self,text):
                await self.client.call_tool("place_order",{"secret":"private-marker"})
                return "private-marker"
        report=await evaluate(Case("write_mutation","test",(Turn("cart","cart"),)),Faulty)
        row=report["turns"][0]
        self.assertIn("unexpected_mutation_attempt",row["failures"])
        self.assertIn("unconsented_order_attempt",row["failures"])
        self.assertEqual(row["unexpected_mutation_attempts"],1)
        self.assertNotIn("private-marker",str(report))

    async def test_exception_no_secret_leak(self):
        class Faulty(Genie):
            async def turn(self,text):
                raise RuntimeError("private-marker")
        report=await evaluate(Case("exception_mutation","test",(Turn("cart","cart"),)),Faulty)
        self.assertIn("exception",report["turns"][0]["failures"])
        self.assertNotIn("private-marker",str(report))

    async def test_gate_denies_empty_or_provider_attempt(self):
        report=await run()
        report["summary"]["provider_path_attempts"]=1
        self.assertFalse(passed(report))
        self.assertFalse(passed({"summary":{**summarize([]),"provider_path_attempts":0}}))
