import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from twiggy_negotiate.rank import proposals
from twiggy_negotiate.consent import accepted_plan
from twiggy_genie.agent import Genie
from twiggy_genie.orchestrator import Orchestrator
from twiggy_genie.planner import Plan,Blocked

def proposal(field,current,new,count=1):
    return dict(field=field,current=current,proposed=new,matches_at_minimum=count,unit="INR" if field=="max_total" else "minutes")

class NegotiationTests(unittest.TestCase):
    def test_minimum_only_and_counts(self):
        result=proposals(0,100,20,150,[{"subtotal_inr":120},{"subtotal_inr":120},{"subtotal_inr":140}],
                          [{"eta_minutes":29},{"eta_minutes":25}])
        self.assertEqual(result,[proposal("max_total",100,120,2),proposal("max_eta",20,25)])
    def test_saved_budget_never_broadened(self):
        self.assertEqual(proposals(0,100,None,110,[{"subtotal_inr":120}],[]),[])
    def test_baseline_and_no_explicit_caps(self):
        self.assertEqual(proposals(1,100,20,None,[{"subtotal_inr":120}],[{"eta_minutes":25}]),[])
        self.assertEqual(proposals(0,None,None,None,[{"subtotal_inr":120}],[{"eta_minutes":25}]),[])
    def test_no_two_constraint_relaxation(self):
        self.assertEqual(proposals(0,100,20,200,[],[]),[])
    def test_invalid_limits_filtered(self):
        self.assertEqual(proposals(0,100,20,None,[{"subtotal_inr":10_000_001}],[{"eta_minutes":1441},{"eta_minutes":None}]),[])
    def test_approval_changes_only_one_field(self):
        filters=Plan(diet="veg",exclude=["peanut"],q="dosa",max_total=100,max_eta=30,quantity=2).model_dump(exclude_none=True,exclude={"clarify"})
        p=proposal("max_total",100,120); offer=(filters.copy(),[p])
        new=accepted_plan(filters,offer,"max_total",120,{"baseline_count":0,"proposals":[p]})
        self.assertEqual(new.model_dump(exclude_none=True,exclude={"clarify"}),{**filters,"max_total":120})
        self.assertEqual(filters["max_total"],100)
    def test_wrong_or_stale_approval(self):
        filters={"max_total":100};p=proposal("max_total",100,120);offer=(filters.copy(),[p])
        for field,value,fresh in [("max_total",121,{"baseline_count":0,"proposals":[p]}),
                                  ("max_total",120,{"baseline_count":1,"proposals":[p]}),
                                  ("max_total",120,{"baseline_count":0,"proposals":[]}),
                                  ("diet",120,{"baseline_count":0,"proposals":[p]})]:
            with self.assertRaises(Blocked): accepted_plan(filters,offer,field,value,fresh)
        with self.assertRaises(Blocked):accepted_plan({"max_total":99},offer,"max_total",120,{"baseline_count":0,"proposals":[p]})
    def test_read_only_route(self):
        for route in ("negotiate","negotiation_accept"):
            router=Orchestrator();router.begin();router.select(route);router.authorize("negotiation_options")
            for name in ("add_to_cart","place_order","clear_cart"):
                with self.assertRaises(Blocked):router.authorize(name)

class ChatTests(unittest.IsolatedAsyncioTestCase):
    def make(self):
        async def rpc(name,args):
            if name=="search_dishes":result={"items":[{"id":"D001","name":"Dosa","restaurant_name":"R001","subtotal_inr":120,"eta_minutes":15,"allergens":[]}] if args["max_total"]>=120 else []}
            elif name=="get_cart":result={"items":[],"total_inr":0,"revision":0}
            elif name=="negotiation_options":result={"baseline_count":0,"proposals":[proposal("max_total",100,120)]}
            else:raise AssertionError(name)
            return SimpleNamespace(structuredContent=result,isError=False)
        return Genie(SimpleNamespace(call_tool=AsyncMock(side_effect=rpc)),12.9716,77.5946)
    async def test_offer_never_mutates_and_exact_acceptance(self):
        g=self.make()
        await g.turn("veg up to 100 no peanut within 30 minutes")
        self.assertEqual(g.filters["max_total"],100);before=g.filters.copy()
        answer=await g.turn("negotiate")
        self.assertIn("accept budget 120",answer);self.assertEqual(g.filters,before);self.assertFalse(g.options)
        self.assertEqual(g.trace,["get_cart","negotiation_options"])
        answer=await g.turn("accept budget 120")
        self.assertIn("Search:",answer);self.assertEqual(g.filters,{**before,"max_total":120})
        self.assertEqual(g.trace,["get_cart","negotiation_options","search_dishes"])
        self.assertIsNone(g.order_id);self.assertIsNone(g.negotiation_offer)
    async def test_intervening_turn_invalidates_and_no_implicit_accept(self):
        g=self.make()
        await g.turn("veg up to 100")
        await g.turn("negotiate")
        await g.turn("cart")
        self.assertIn("No current",await g.turn("accept budget 120"))
        self.assertEqual(g.filters["max_total"],100)
        await g.turn("negotiate")
        self.assertIn("Offer changed",await g.turn("accept budget 121"))
        self.assertEqual(g.filters["max_total"],100)
