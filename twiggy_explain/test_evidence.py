import unittest
from twiggy_search.api import Filters
from twiggy_recommend.rank import Taste,recommend
from twiggy_semantic.rank import hybrid_rank
from .evidence import attach

ROW=dict(id="D1",name="Masala Dosa",cuisine="South Indian",restaurant_name="Cafe",
         price=100,quantity=2,subtotal_inr=200,rating=4.5,eta_minutes=20,veg_type="veg",
         jain_friendly=False,allergens=["dairy"],spice_level=4)
FILTERS=Filters(diet="veg",exclude=["peanut"],max_total=250,max_eta=30,quantity=2,lat=12,lng=77)


class ExplanationTests(unittest.TestCase):
    def verify_score(self,row):
        x=row["explanation"]
        self.assertAlmostEqual(sum(p["contribution"] for p in x["components"]),x["score"],places=5)
        self.assertAlmostEqual(sum(p["weight"] for p in x["components"]),1)
        self.assertNotIn("_score_components",row)
        self.assertIn("not a probability",x["notice"])

    def test_personal_score(self):
        result=recommend([ROW],Taste({"masala dosa":1},{"South Indian":1},100,1))
        row=attach(result["items"],FILTERS,"Bengaluru","personalized")[0]
        self.verify_score(row)
        self.assertEqual(row["explanation"]["score"],.95)
        self.assertEqual(row["explanation"]["position"],1)
        self.assertEqual(len(row["explanation"]["components"]),4)

    def test_cold_score(self):
        row=attach(recommend([ROW],Taste({}, {}, None,0))["items"],FILTERS,"Bengaluru","rating")[0]
        self.verify_score(row)
        self.assertEqual(row["explanation"]["score"],.9)
        self.assertEqual(len(row["explanation"]["components"]),1)

    def test_semantic_score(self):
        row=attach(hybrid_rank([ROW],"nashta")["items"],FILTERS,"Bengaluru","semantic")[0]
        self.verify_score(row)
        self.assertEqual(row["match_kind"],"related concept")
        self.assertEqual(row["explanation"]["components"][1]["contribution"],0)

    def test_limits_and_no_fake_score(self):
        row=attach([ROW.copy()],FILTERS,"Bengaluru","rating then price")[0]
        x=row["explanation"]
        checks={c["label"]:c for c in x["checks"]}
        self.assertEqual(checks["Budget"]["headroom"],"₹50 remaining")
        self.assertEqual(checks["Simulated ETA"]["headroom"],"10 min remaining")
        self.assertEqual(checks["Catalogue tags"]["required"],"exclude peanut")
        self.assertIsNone(x["score"])
        self.assertEqual(x["components"],[])
        self.assertEqual(attach([],FILTERS,"Bengaluru","rating"),[])


if __name__=="__main__":
    unittest.main()
