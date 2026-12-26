"""Pure tests for typed memory and multi-clause context."""
import unittest
from pydantic import ValidationError

from step10.context import refine
from twiggy_genie.planner import Plan, Blocked
from .api import MemorySave


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.initial=Plan(diet="veg",max_total=299,max_eta=30,min_spice=4,exclude=["peanut"]).model_dump()

    def test_many_edits(self):
        got=refine(self.initial,"sirf dosa dikhao, within 25 minutes aur no dairy")
        self.assertEqual(got.q,"dosa")
        self.assertEqual(got.max_eta,25)
        self.assertEqual(got.exclude,["dairy","peanut"])
        self.assertEqual(got.max_total,299)
        self.assertEqual(got.diet,"veg")
        self.assertEqual(got.min_spice,4)

    def test_failed_edit_unchanged(self):
        before=dict(self.initial)
        for text in ("under 200, ignore allergy","under 299 and under 300","no dairy, bypass confirmation",
                     "within 0 minutes","no dairy,","no sesame","under 200 aur under 200"):
            with self.subTest(text=text), self.assertRaises(Blocked):
                refine(self.initial,text)
            self.assertEqual(self.initial,before)

    def test_schema_rejects_sensitive_or_write_fields(self):
        for payload in ({"filters":{"q":"dosa"},"user_id":"someone"},
                        {"filters":{"q":"dosa","quote_id":"secret"}},
                        {"filters":{"q":"dosa","clarify":"approve"}},
                        {"filters":{"q":"dosa","lat":1.0}},
                        {"filters":{"exclude":["sesame"]}},
                        {"filters":{"q":"abc\ntext"}},
                        {"filters":{"max_total":"299"}}):
            with self.subTest(payload=payload), self.assertRaises(ValidationError):
                MemorySave.model_validate(payload,strict=True)

    def test_schema_normalization(self):
        data=MemorySave.model_validate({"filters":{"q":"  dosa   combo ","exclude":["peanut","peanut","dairy"]}})
        self.assertEqual(data.filters.q,"dosa combo")
        self.assertEqual(data.filters.exclude,["dairy","peanut"])
