import asyncio
import unittest
from unittest.mock import AsyncMock,patch
from types import SimpleNamespace
from twiggy_genie.planner import Plan,Blocked,plan_search
from twiggy_auth.app import Profile
from twiggy_catalog.__main__ import read_source
from twiggy_search.api import travel
from step11.app import CENTERS
from .audit import counts
from .run import verify_choice


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        restaurants,cls.dishes,_=read_source()
        cls.shops={r["id"]:r for r in restaurants}
        cls.menus={d["id"]:d for d in cls.dishes}

    def test_model_cannot_override_explicit_one_or_nonveg(self):
        with patch("twiggy_genie.planner.model_plan",AsyncMock(return_value=Plan(quantity=4,diet="veg"))):
            result=asyncio.run(plan_search("order one non veg biryani",True))
        self.assertEqual((result.quantity,result.diet),(1,"nonveg"))

    def test_conflicting_quantity(self):
        with self.assertRaises(Blocked):
            asyncio.run(plan_search("order 2 dosa for three",True))

    def test_source_availability(self):
        profile=Profile(city="Bengaluru",diet="veg",allergens=[],budget=1000)
        result=counts(Plan(q="nonexistent xyz"),profile,self.dishes,self.shops)
        self.assertEqual(result["first_empty_stage"],"name_cuisine_restaurant")
        self.assertEqual(result["eligible_count"],0)
        result=counts(Plan(q="dosa",max_total=0),profile,self.dishes,self.shops)
        self.assertGreater(result["stages"]["name_cuisine_restaurant"],0)
        self.assertGreater(result["cheapest_eligible_before_budget"],0)
        self.assertEqual(result["first_empty_stage"],"budget")

    def test_evaluator_rejects_mislabeled_values(self):
        d=self.menus["D0001"];r=self.shops[d["restaurant_id"]]
        point=SimpleNamespace(lat=CENTERS[r["city"]][0],lng=CENTERS[r["city"]][1])
        profile=Profile(city=r["city"],diet="veg",allergens=[],budget=None)
        item=dict(id=d["id"],name=d["name"],restaurant_id=r["id"],restaurant_name=r["name"],
                  price=d["price"],quantity=1,subtotal_inr=d["price"],allergens=d["allergens"],
                  veg_type=d["veg_type"],spice_level=d["spice_level"],eta_minutes=d["prep_minutes"]+travel(SimpleNamespace(**r),point))
        verify_choice(item,profile,{},"",self.menus,self.shops,{})
        for changed in ({"price":1},{"eta_minutes":1},{"name":"Incorrect"},{"quantity":2}):
            with self.subTest(changed=changed):
                with self.assertRaises(AssertionError):
                    verify_choice({**item,**changed},profile,{},"",self.menus,self.shops,{"quantity":1})
