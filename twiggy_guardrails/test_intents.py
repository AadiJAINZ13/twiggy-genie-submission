import unittest
import asyncio
from .intents import explicit_exclusions
from twiggy_genie.planner import Blocked, plan_search


class GuardrailTests(unittest.TestCase):
    def test_supported(self):
        for raw,tags in [
            ("spicy veg under 300 within 30 minutes no peanuts",["peanut"]),
            ("food without dairy and eggs under 350",["dairy","egg"]),
            ("gluten-free Jain food",["gluten"]),
            ("no peanuts, I am vegetarian",["peanut"]),
            ("no peanuts or dairy, within 30 minutes",["dairy","peanut"]),
            ("allergic to soy",["soy"]),
            ("no tree nuts",["tree_nut"]),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(explicit_exclusions(raw),tags)

    def test_unknown_negative_tail(self):
        for raw in ["no dairy and sesame","no peanuts, mystery powder",
                    "without coriander","no dairy and mystery free",
                    "peanut free and mystery free","allergic to unknown",
                    "bina peanut","no\u200b peanuts","gluten intolerance",
                    "no peanut butter"]:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    explicit_exclusions(raw)

    def test_budget_and_time(self):
        p=asyncio.run(plan_search("spicy veg under 300 within 30 minutes no peanuts"))
        self.assertEqual((p.max_total,p.max_eta,p.exclude),(299,30,["peanut"]))
        for raw in ["veg under 300.50","veg under 1,000","veg in 2 hours","veg 300 rupees"]:
            with self.subTest(raw=raw):
                with self.assertRaises(Blocked):
                    asyncio.run(plan_search(raw))

    def test_unknown_blocks_before_model(self):
        with self.assertRaises(Blocked):
            asyncio.run(plan_search("veg without unknown ingredient",True))
