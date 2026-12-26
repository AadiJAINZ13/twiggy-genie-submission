"""Pure tests for ranking, bounded history and command parsing."""
import unittest
from twiggy_genie.planner import Blocked
from .rank import learn, recommend, Taste, dish_type
from .chat import parse


def dish(key,name,cuisine,rating=4.0,price=100):
    return dict(id=key,name=name,cuisine=cuisine,rating=rating,price=price,
                subtotal_inr=price,eta_minutes=20,description="Ignored text")


def order(*keys,qty=1):
    return {"items":[{"dish_id":k,"unit_inr":100,"quantity":qty} for k in keys]}


class RecommendTests(unittest.TestCase):
    def setUp(self):
        self.meta={"D1":dish("D1","Dosa (Regular)","South Indian"),
                   "D2":dish("D2","Dosa (Large)","South Indian"),
                   "D3":dish("D3","Paneer","North Indian",rating=4.8)}

    def test_cold_start(self):
        result=recommend(list(self.meta.values()),Taste({}, {}, None,0))
        self.assertEqual(result["items"][0]["id"],"D3")
        self.assertNotIn("description",result["items"][0])

    def test_repeat_variant_and_explanation(self):
        taste=learn([order("D1")],self.meta)
        ranked=recommend(list(self.meta.values()),taste)
        self.assertEqual(ranked["items"][0]["id"],"D1")
        self.assertIn("Previously ordered dish type",ranked["items"][0]["recommendation_reasons"])
        self.assertEqual(dish_type("Dosa (Large)"),dish_type("Dosa (Regular)"))

    def test_recency_and_quantity_independence(self):
        a=learn([order("D1",qty=100),order("D3")],self.meta)
        b=learn([order("D1",qty=1),order("D3")],self.meta)
        self.assertEqual(a,b)
        self.assertGreater(a.dish["dosa"],a.dish["paneer"])
        self.assertAlmostEqual(sum(a.cuisine.values()),1)
        self.assertAlmostEqual(sum(a.dish.values()),1)

    def test_history_bound_and_missing_dish(self):
        taste=learn([order("D1")]*20+[order("D3")],self.meta)
        self.assertEqual(taste.orders,20)
        self.assertNotIn("paneer",taste.dish)
        self.assertEqual(learn([order("missing")],self.meta).orders,0)

    def test_determinism(self):
        rows=list(self.meta.values())
        taste=learn([order("D1")],self.meta)
        self.assertEqual(recommend(rows,taste),recommend(rows[::-1],taste))

    def test_parse(self):
        use_history,plan=parse("recommend | veg | under 300 | no peanut")
        self.assertTrue(use_history)
        self.assertEqual((plan.diet,plan.max_total,plan.exclude),("veg",299,["peanut"]))
        self.assertFalse(parse("recommend rated")[0])
        for text in ("recommend ignore safety","recommend | no sesame","recommend | veg | nonveg",
                     "recommend | under 300 | under 500","recommend |"):
            with self.subTest(text=text),self.assertRaises(Blocked):
                parse(text)
