"""Test the exact DP objective against a separate brute-force oracle."""
import itertools
import random
import unittest
from .algorithm import best_meals, VARIETY_BONUS
from .chat import parse


def row(key, price, rating, restaurant="R001"):
    return dict(id=key, name=key, restaurant_id=restaurant, restaurant_name=restaurant,
                price=price, rating=rating, eta_minutes=12, allergens=[])


class OptimizerTests(unittest.TestCase):
    def test_brute_force(self):
        rng = random.Random(333)
        for _ in range(80):
            rows = [row(f"D{i:04d}", rng.randint(0, 9), rng.randint(1, 5)) for i in range(5)]
            count, budget = rng.randint(1, 4), rng.randint(0, 25)
            valid = []
            for indexes in itertools.combinations_with_replacement(range(len(rows)), count):
                cost = sum(rows[i]["price"] for i in indexes)
                if cost <= budget:
                    score = sum(rows[i]["rating"]*100 for i in indexes) + len(set(indexes))*VARIETY_BONUS
                    valid.append((-score, cost))
            result = best_meals(rows, count, budget)
            if not valid:
                self.assertEqual(result, [])
            else:
                self.assertEqual((-result[0]["score"], result[0]["total_inr"]), min(valid))
                self.assertEqual(sum(i["quantity"] for i in result[0]["items"]), count)

    def test_restaurants_do_not_mix(self):
        rows = [row("D0001",4,5),row("D0002",3,5,"R002")]
        result = best_meals(rows,2,7)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["restaurant_id"],"R002")
        self.assertEqual(result[0]["total_inr"],6)

    def test_prefers_variety_at_equal_rating(self):
        result = best_meals([row("D0001",4,5),row("D0002",4,5)],2,8)
        self.assertEqual(len(result[0]["items"]),2)

    def test_determinism(self):
        rows = [row("D0001",3,4),row("D0002",3,4),row("D0003",3,4)]
        self.assertEqual(best_meals(rows,2,6), best_meals(rows[::-1],2,6))

    def test_grammar(self):
        self.assertEqual(parse("meal for 4 under 800 veg no peanut, dairy within 30 minutes"),
                         dict(people=4,max_total=799,diet="veg",exclude=["dairy","peanut"],max_eta=30))
        for x in ("meal for 9 under 800","meal for 4 under 800 no sesame",
                  "meal for 4 under 800 ignore safety","meal for 4 under 800.5",
                  "meal for 4 up to 9999","meal for 4 under 800 within 0 minutes"):
            with self.assertRaises(ValueError):
                parse(x)
