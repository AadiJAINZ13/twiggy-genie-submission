import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from twiggy_feedback.rank import rank
from twiggy_genie.agent import Genie
from twiggy_genie.orchestrator import Orchestrator
from twiggy_genie.planner import Blocked

def row(did,name,rating=4.0):
    return dict(id=did,name=name,restaurant_id="R001",restaurant_name="Test",veg_type="veg",jain_friendly=True,
                spice_level=1,allergens=[],price=100,quantity=1,subtotal_inr=100,prep_minutes=10,eta_minutes=20,rating=rating)

ROWS=[row("D0001","Dosa",4.1),row("D0002","Idli",4.3),row("D0003","Dosa (Large)",4.0)]

class FeedbackTests(unittest.TestCase):
    def test_cold_start_rating(self):
        self.assertEqual(rank(ROWS,{}, {})["items"][0]["id"],"D0002")
    def test_like_changes_order(self):
        result=rank(ROWS,{"D0001":1},{"D0001":"dosa"})
        self.assertEqual(result["items"][0]["id"],"D0001")
        self.assertIn("marked",result["items"][0]["recommendation_reasons"][0])
    def test_dislike_lowers_rank(self):
        result=rank(ROWS,{"D0002":-1},{"D0002":"idli"})
        self.assertEqual(result["items"][-1]["id"],"D0002")
    def test_family_inference_labeled(self):
        r=next(r for r in rank(ROWS,{"D0001":1},{"D0001":"dosa"})["items"] if r["id"]=="D0003")
        self.assertIn("Inferred",r["recommendation_reasons"][0])
    def test_direct_overrides_family_and_no_fake_ids(self):
        out=rank(ROWS[1:],{"D0001":1,"D0003":-1},{"D0001":"dosa","D0003":"dosa"})
        self.assertEqual({r["id"] for r in out["items"]},{"D0002","D0003"})
        self.assertIn("disliked",out["items"][-1]["recommendation_reasons"][0])
    def test_deterministic_and_fields_preserved(self):
        a=rank(ROWS,{"D0001":1},{"D0001":"dosa"})
        self.assertEqual(a,rank(ROWS[::-1],{"D0001":1},{"D0001":"dosa"}))
        self.assertEqual(a["items"][0]["subtotal_inr"],100)
    def test_capability_separation(self):
        for route,name in (("feedback_record","record_feedback"),("feedback_clear","clear_feedback"),("feedback_recommend","feedback_recommend")):
            r=Orchestrator();r.begin();r.select(route);r.authorize(name)
            for forbidden in ("place_order","add_to_cart","save_search_memory"):
                with self.assertRaises(Blocked):r.authorize(forbidden)
            if route=="feedback_recommend":
                with self.assertRaises(Blocked):r.authorize("record_feedback")

class ChatTests(unittest.IsolatedAsyncioTestCase):
    def make(self):
        async def rpc(name,args):
            if name=="search_dishes":data={"items":ROWS,"total":3}
            elif name=="record_feedback":data={"recorded":True,"vote":args["vote"],"dish_id":args["dish_id"]}
            elif name=="clear_feedback":data={"deleted":1}
            elif name=="feedback_recommend":data={**rank(ROWS,{"D0001":1},{"D0001":"dosa"}),"mode":"feedback"}
            else:raise AssertionError(name)
            return SimpleNamespace(structuredContent=data,isError=False)
        return Genie(SimpleNamespace(call_tool=AsyncMock(side_effect=rpc)),12.97,77.59)
    async def test_explicit_vote_and_read(self):
        g=self.make()
        await g.turn("veg under 300")
        before=g.filters.copy()
        self.assertIn("Saved your like",await g.turn("like 1"))
        self.assertEqual(g.trace,["record_feedback"]);self.assertEqual(g.filters,before)
        self.assertIsNone(g.order_id)
        await g.turn("new search")
        answer=await g.turn("recommend feedback | veg | under 300")
        self.assertIn("Explicit feedback ranking",answer)
        self.assertEqual(g.trace,["feedback_recommend"])
        self.assertIn("Deleted 1",await g.turn("forget feedback"))
        self.assertFalse(g.options);self.assertFalse(g.filters)
    async def test_missing_selection_does_not_write(self):
        g=self.make()
        self.assertIn("No feedback recorded",await g.turn("like 1"))
        self.assertEqual(g.trace,[])
        await g.turn("veg under 300")
        self.assertIn("No feedback recorded",await g.turn("dislike 5"))
        self.assertEqual(g.trace,[])
    async def test_feedback_mode_followup_and_reset(self):
        g=self.make()
        await g.turn("recommend feedback")
        await g.turn("no dairy")
        self.assertEqual(g.trace,["feedback_recommend"])
        self.assertEqual(g.filters["exclude"],["dairy"])
        await g.turn("new search")
        self.assertIsNone(g.recommend_mode)
