"""Correctness of the optimized path versus pre-optimization implementation."""
import random
import shutil
import tempfile
import unittest
from pathlib import Path
from sqlalchemy import select, update, insert
from sqlalchemy.orm import Session
from twiggy_catalog.models import Dish, DishAllergen, Restaurant, engine_for
from twiggy_search.api import DB, Filters, matches
from .reference import reference_matches
from .bench import scenarios,timed


class SearchParityTests(unittest.TestCase):
    def test_fixed_scenarios(self):
        for name,q,f in scenarios():
            with self.subTest(name=name):
                self.assertEqual(timed(reference_matches,q,f)[0],timed(matches,q,f)[0])

    def test_randomized_filters(self):
        rnd=random.Random(29)
        cities=["Mumbai","Delhi","Bengaluru","Hyderabad","Chennai","Pune"]
        tags=["dairy","egg","gluten","peanut","shellfish","soy","tree_nut"]
        for n in range(36):
            q=select(Dish,Restaurant).join(Restaurant).where(
                Restaurant.city==rnd.choice(cities),Restaurant.is_open.is_(True))
            lower=rnd.randrange(6)
            f=Filters(diet=rnd.choice(["any","veg","jain","egg","nonveg"]),
                      exclude=rnd.sample(tags,rnd.randrange(8)),min_spice=lower,max_spice=rnd.randint(lower,5),
                      max_total=rnd.choice([None,0,149,300,699,1200]),quantity=rnd.randint(1,5),
                      q=rnd.choice(["","rice","dosa","%","_"]),lat=12.9716,lng=77.5946,
                      max_eta=rnd.choice([None,30,60,1440]))
            with self.subTest(case=n):
                self.assertEqual(timed(reference_matches,q,f)[0],timed(matches,q,f)[0])

    def test_price_boundary_and_no_stale_tags(self):
        # Modify a private temporary copy only; never change the verified catalogue.
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"test.sqlite3";shutil.copyfile(DB,path)
            engine=engine_for(path)
            q=select(Dish,Restaurant).join(Restaurant).where(Dish.id=="D0001")
            f=Filters(quantity=3,max_total=1028)
            try:
                with Session(engine) as db:
                    self.assertEqual(matches(db,q,f),[])
                    expected=matches(db,q,Filters(quantity=3,max_total=1029))
                    self.assertEqual(expected[0]["subtotal_inr"],1029)
                with engine.begin() as conn:
                    conn.execute(update(Dish).where(Dish.id=="D0001").values(price=340))
                    conn.execute(insert(DishAllergen).values(dish_id="D0001",allergen="dairy"))
                with Session(engine) as db:
                    rows=matches(db,q,f)
                    self.assertEqual(rows[0]["subtotal_inr"],1020)
                    self.assertIn("dairy",rows[0]["allergens"])
                    self.assertEqual(matches(db,q,Filters(exclude=["dairy"])),[])
            finally:
                engine.dispose()
