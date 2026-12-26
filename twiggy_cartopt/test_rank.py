import unittest
from .rank import rank
from .api import CompareRequest, SwapRequest
from pydantic import ValidationError


class RankTests(unittest.TestCase):
    def test_no_tradeoffs_and_stable_order(self):
        current=dict(dish_id="D0001",total_inr=300,eta_minutes=30,rating=4.0)
        def row(dish_id,cost,eta,rating=4.0):
            return dict(dish_id=dish_id,total_inr=cost,eta_minutes=eta,rating=rating)
        rows=[row("D0002",200,31),row("D0003",301,20),row("D0004",300,30),
              row("D0005",250,30),row("D0006",300,20),row("D0007",250,25),
              row("D0001",100,10),row("D0008",250,25)]
        self.assertEqual([r["dish_id"] for r in rank(current,rows)],["D0007","D0008","D0005","D0006"])
        self.assertEqual(rank(current,rows),rank(current,list(reversed(rows))))
        self.assertEqual(rank(current,rows,1)[0]["savings_inr"],50)

    def test_strict_inputs(self):
        base=dict(revision=0,lat=12.97,lng=77.59)
        for bad in ({"revision":"0"},{"max_total":True},{"quantity":2},{"user_id":"x"},{"min_spice":5,"max_spice":3}):
            with self.assertRaises(ValidationError):CompareRequest.model_validate(dict(base,**bad))
        with self.assertRaises(ValidationError):SwapRequest.model_validate(dict(base,dish_id="D0001",offer_token="fake"))
