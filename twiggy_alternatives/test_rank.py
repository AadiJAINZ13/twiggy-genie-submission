import unittest
from .rank import rank


def dish(key,name,rating=4.0,price=100):
    return dict(id=key,name=name,rating=rating,subtotal_inr=price,eta_minutes=25,description="untrusted")


class AlternativeRankingTests(unittest.TestCase):
    def test_related_above_unrelated(self):
        rows=[dish("1","Pizza",5),dish("2","Pulao"),dish("3","Paneer Biryani")]
        result=rank(rows,"chicken biryani",5)
        self.assertEqual([r["id"] for r in result],["3","2","1"])
        self.assertEqual(result[0]["alternative_kind"],"shared name terms")
        self.assertEqual(result[1]["alternative_kind"],"related family")
        self.assertEqual(result[2]["alternative_kind"],"different dish")

    def test_unknown_is_not_claimed_similar(self):
        result=rank([dish("2","Dosa"),dish("1","Pizza")],"unknown",2)
        self.assertEqual([x["id"] for x in result],["1","2"])
        self.assertTrue(all(x["alternative_kind"]=="different dish" for x in result))
        self.assertNotIn("description",result[0])

    def test_deterministic_limit_and_empty(self):
        rows=[dish("3","Rice",4,90),dish("2","Rice",4,90),dish("1","Rice",3,50)]
        self.assertEqual(rank(rows,"rice",2),rank(rows[::-1],"rice",2))
        self.assertEqual([x["id"] for x in rank(rows,"rice",2)],["2","3"])
        self.assertEqual(rank([],"rice",5),[])
