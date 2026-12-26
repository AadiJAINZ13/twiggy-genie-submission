import random
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from twiggy_pareto.rank import pareto,dominates,MAX_ROWS
from twiggy_genie.agent import Genie
from twiggy_genie.orchestrator import Orchestrator
from twiggy_genie.planner import Blocked

def row(id,cost,eta,rating):
    return dict(id=id,name="Dish "+id,restaurant_id="R001",restaurant_name="Restaurant",veg_type="veg",jain_friendly=True,
                spice_level=1,allergens=[],price=cost,quantity=1,subtotal_inr=cost,prep_minutes=5,eta_minutes=eta,rating=rating)

ROWS=[row("A",100,30,4),row("B",140,15,4.2),row("C",190,25,4.8),row("D",200,40,3)]

class ParetoTests(unittest.TestCase):
    def test_exact_frontier(self):
        out=pareto(ROWS)
        self.assertEqual({r["id"] for r in out["items"]},{"A","B","C"})
        self.assertEqual((out["eligible_total"],out["dominated_total"],out["total"]),(4,1,3))
    def test_equal_vectors_preserved_and_deterministic(self):
        rows=ROWS+[row("E",100,30,4)]
        self.assertEqual(pareto(rows),pareto(rows[::-1]))
        self.assertIn("E",{r["id"] for r in pareto(rows)["items"]})
        self.assertFalse(dominates((1,2,3),(1,2,3)))
    def test_extremes_and_balanced(self):
        out=pareto(ROWS)["items"]
        self.assertIn("balanced",out[0]["pareto_labels"])
        for label,key in [("lowest price","A"),("fastest ETA","B"),("highest rating","C")]:
            self.assertIn(label,next(x for x in out if x["id"]==key)["pareto_labels"])
    def test_quantity_adjusted_price_not_unit_price(self):
        a=row("A",100,10,4);a.update(quantity=3,subtotal_inr=300)
        b=row("B",200,10,4)
        self.assertEqual([r["id"] for r in pareto([a,b])["items"]],["B"])
    def test_zero_range_and_single(self):
        out=pareto([ROWS[0]])["items"][0]
        self.assertEqual(out["pareto_evidence"]["max_regret"],0)
        self.assertEqual(len(out["pareto_labels"]),4)
    def test_truncation_and_empty(self):
        result=pareto(ROWS,2)
        self.assertTrue(result["truncated"]);self.assertEqual(result["total"],3)
        self.assertEqual(pareto([])["items"],[])
    def test_invalid_and_bounded(self):
        for rows in ([{**ROWS[0],"eta_minutes":None}], [{**ROWS[0],"rating":float("nan")}], [ROWS[0],ROWS[0]], [ROWS[0]]*(MAX_ROWS+1)):
            with self.assertRaises(ValueError): pareto(rows)
        with self.assertRaises(ValueError): pareto(ROWS,0)
    def test_random_oracle(self):
        rng=random.Random(47)
        for _ in range(25):
            rows=[row(str(i),rng.randint(1,9),rng.randint(1,9),rng.randint(1,5)) for i in range(15)]
            expected={a["id"] for a in rows if not any(b["subtotal_inr"]<=a["subtotal_inr"] and b["eta_minutes"]<=a["eta_minutes"] and b["rating"]>=a["rating"] and (b["subtotal_inr"]<a["subtotal_inr"] or b["eta_minutes"]<a["eta_minutes"] or b["rating"]>a["rating"]) for b in rows)}
            self.assertEqual({r["id"] for r in pareto(rows,20)["items"]},expected)
    def test_read_only_capability(self):
        router=Orchestrator();router.begin();router.select("pareto")
        router.authorize("pareto_search")
        for name in ("place_order","add_to_cart","graph_search","clear_cart"):
            with self.assertRaises(Blocked):router.authorize(name)

class ChatTests(unittest.IsolatedAsyncioTestCase):
    async def test_mode_refine_reset_and_selection(self):
        client=SimpleNamespace(call_tool=AsyncMock(return_value=SimpleNamespace(structuredContent=pareto(ROWS),isError=False)))
        g=Genie(client,12.9716,77.5946)
        answer=await g.turn("pareto | veg | under 300 | no peanut | within 30 minutes")
        self.assertIn("non-dominated",answer);self.assertEqual(g.trace,["pareto_search"]);self.assertIsNone(g.order_id)
        await g.turn("no dairy")
        self.assertEqual(g.trace,["pareto_search"]);self.assertEqual(g.filters["exclude"],["dairy","peanut"])
        await g.turn("save search")
        self.assertNotIn("save_search_memory",g.trace)
        await g.turn("new search")
        self.assertFalse(g.pareto_mode);self.assertFalse(g.options)
        await g.turn("discover nashta")
        self.assertEqual(g.trace,["semantic_search"])
