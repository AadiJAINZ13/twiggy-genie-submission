import unittest
from twiggy_explain.inspector import decision

class InspectorTests(unittest.TestCase):
    def test_graph_summary_projection(self):
        r=decision("graph",dict(total=3,graph=dict(nodes=20,edges=24,visited=15,max_depth=3,secret="unused"),prompt="private"))
        self.assertEqual(r,dict(kind="graph",total=3,graph=dict(nodes=20,edges=24,visited=15,max_depth=3)))
    def test_pareto_projection(self):
        self.assertEqual(decision("pareto",dict(total=2,eligible_total=4,dominated_total=2,owner="private")),
                         dict(kind="pareto",total=2,eligible_total=4,dominated_total=2))
    def test_whatif_summary_only(self):
        row=dict(count=3,min_subtotal_inr=90,min_eta_minutes=20,max_rating=4.5,owner="private")
        r=decision("what_if",dict(baseline=row,comparisons=[dict(field="max_total",requested=500,effective=275,count_delta=0,metrics=row,token="private")]))
        self.assertNotIn("private",str(r));self.assertEqual(r["comparisons"][0]["effective"],275)
        self.assertEqual(r["baseline"]["count"],3)
    def test_negotiation_proposals_not_raw(self):
        r=decision("negotiation",dict(baseline_count=0,proposals=[dict(field="max_total",current=100,proposed=120,matches_at_minimum=1,token="private")]))
        self.assertNotIn("private",str(r));self.assertEqual(r["proposals"][0]["proposed"],120)
    def test_missing_invalid_numbers(self):
        self.assertEqual(decision("literal",dict(total=float("nan"))),dict(kind="literal",total=None))
        self.assertEqual(decision("literal",dict(total="7")),dict(kind="literal",total=None))
        with self.assertRaises(ValueError):decision("prompt",{})
    def test_bounds(self):
        row=dict(count=1,min_subtotal_inr=1,min_eta_minutes=1,max_rating=1)
        entry=dict(field="quantity",requested=2,effective=2,count_delta=0,metrics=row)
        self.assertEqual(len(decision("what_if",dict(baseline=row,comparisons=[entry]*5))["comparisons"]),3)

    def test_availability_projection(self):
        stages=dict(city=500,open=475,name_cuisine_restaurant=20,diet=12,allergens=9,spice=9,budget=0,eta=0)
        r=decision("literal",dict(total=0,availability=dict(stages=dict(stages,secret="private"),first_blocker="fake")))
        self.assertEqual(r["availability"],dict(stages=stages,first_blocker="budget"))
        self.assertNotIn("private",str(r))
        for bad in (dict(stages,eta=1),dict(stages,city=True),dict(stages,budget=-1),dict(stages,open=501)):
            self.assertNotIn("availability",decision("literal",dict(total=0,availability=dict(stages=bad))))
        self.assertNotIn("availability",decision("literal",dict(total=1,availability=dict(stages=stages))))
        self.assertNotIn("availability",decision("semantic",dict(total=0,availability=dict(stages=stages))))
