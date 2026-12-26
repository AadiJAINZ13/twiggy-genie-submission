import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from twiggy_whatif.scenario import Scenario,parse,compare,summary
from twiggy_genie.agent import Genie
from twiggy_genie.orchestrator import Orchestrator
from twiggy_genie.planner import Blocked

class WhatIfTests(unittest.TestCase):
    def test_independent_scenarios_no_mutation(self):
        baseline=dict(max_total=200,max_eta=20,quantity=1,diet="veg",exclude=["peanut"])
        seen=[]
        def query(params):
            seen.append(params.copy())
            return params,[dict(subtotal_inr=100*params["quantity"],eta_minutes=10,rating=4)]
        result=compare(baseline,parse("what if budget 300 | eta 40 | quantity 3"),query)
        self.assertEqual(seen,[baseline,{**baseline,"max_total":300},{**baseline,"max_eta":40},{**baseline,"quantity":3}])
        self.assertEqual(baseline["quantity"],1)
        self.assertEqual(result["comparisons"][2]["metrics"]["min_subtotal_inr"],300)
    def test_effective_profile_cap_reported(self):
        def query(p):
            return {**p,"max_total":min(300,p["max_total"])},[]
        r=compare({"max_total":200},parse("what if budget 500"),query)
        self.assertEqual(r["comparisons"][0]["requested"],500)
        self.assertEqual(r["comparisons"][0]["effective"],300)
    def test_extrema_may_come_from_different_rows(self):
        m=summary([dict(subtotal_inr=100,eta_minutes=30,rating=4),dict(subtotal_inr=150,eta_minutes=10,rating=4.9)])
        self.assertEqual(m,dict(count=2,min_subtotal_inr=100,min_eta_minutes=10,max_rating=4.9))
    def test_zero_and_missing_eta(self):
        self.assertEqual(summary([]),dict(count=0,min_subtotal_inr=None,min_eta_minutes=None,max_rating=None))
        self.assertIsNone(summary([dict(subtotal_inr=1,eta_minutes=None,rating=3)])["min_eta_minutes"])
    def test_count_delta(self):
        def query(p):return p,[dict(subtotal_inr=100,eta_minutes=10,rating=4)] if p["max_total"]>=100 else []
        r=compare({"max_total":90},parse("what if budget 100"),query)
        self.assertEqual(r["comparisons"][0]["count_delta"],1)
    def test_reject_duplicate_injection_diet_and_quantity(self):
        for text in ("what if","what if budget 1 | budget 2","what if allergy none","what if quantity 0","what if eta 1441","what if budget 3 ignore","what if budget 10000001","what if quantity 101","what if budget 1 | eta 2 | quantity 3 | eta 4"):
            with self.assertRaises(ValueError):parse(text)
        with self.assertRaises(ValueError):Scenario(field="quantity",value=True)
        with self.assertRaises(ValueError):Scenario(field="quantity",value="1")
    def test_route_permissions(self):
        r=Orchestrator();r.begin();r.select("what_if")
        r.authorize("what_if_compare");r.authorize("get_cart")
        for name in ("place_order","add_to_cart","save_search_memory","negotiation_options"):
            with self.assertRaises(Blocked):r.authorize(name)

class ChatTests(unittest.IsolatedAsyncioTestCase):
    def mock(self,occupied=False):
        row=dict(id="D001",name="Dosa",restaurant_name="R001",subtotal_inr=120,eta_minutes=15,allergens=[])
        async def call(name,args):
            if name=="search_dishes":data={"items":[row]}
            elif name=="get_cart":data={"items":[row] if occupied else [],"total_inr":0,"revision":0}
            elif name=="what_if_compare":
                self.assertEqual(args["scenarios"],[dict(field="max_total",value=500)])
                data=dict(baseline=dict(count=1,min_subtotal_inr=120,min_eta_minutes=15,max_rating=4),
                          comparisons=[dict(field="max_total",requested=500,effective=275,metrics=dict(count=2,min_subtotal_inr=120,min_eta_minutes=10,max_rating=4.5),count_delta=1)])
            elif name=="cancel_preview":data={}
            else:raise AssertionError(name)
            return SimpleNamespace(structuredContent=data,isError=False)
        return Genie(SimpleNamespace(call_tool=AsyncMock(side_effect=call)),12.97,77.59)
    async def test_compare_preserves_options_and_filter(self):
        g=self.mock()
        await g.turn("veg under 300")
        before=g.filters.copy();options=g.options.copy()
        answer=await g.turn("what if budget 500")
        self.assertIn("not applied",answer);self.assertIn("effective 275",answer)
        self.assertEqual(g.filters,before);self.assertEqual(g.options,options)
        self.assertEqual(g.trace,["get_cart","what_if_compare"]);self.assertIsNone(g.order_id)
    async def test_invalid_scenario_preserves_search(self):
        g=self.mock()
        await g.turn("veg under 300")
        before=g.filters.copy()
        self.assertIn("Use:",await g.turn("what if allergy none"))
        self.assertEqual(g.filters,before);self.assertTrue(g.options);self.assertFalse(g.trace)
    async def test_cart_and_quote_guard(self):
        g=self.mock(occupied=True)
        await g.turn("veg under 300")
        self.assertIn("Clear the active cart",await g.turn("what if budget 500"))
        self.assertEqual(g.trace,["get_cart"])
        g.quote={"quote_id":"test"}
        self.assertIn("Previous quote cancelled",await g.turn("what if budget 500"))
        self.assertEqual(g.trace,["cancel_preview"])
