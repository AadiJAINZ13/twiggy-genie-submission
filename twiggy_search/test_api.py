"""HTTP tests compared with the supplied raw JSON, independent of ORM queries."""
import unittest
from unittest.mock import patch
from pathlib import Path
import httpx
from twiggy_catalog.__main__ import read_source
from .app import app


class Tests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.restaurants, cls.dishes, _ = read_source()

    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

    async def fetch(self, path, status=200, **params):
        response = await self.client.get(path, params=params)
        self.assertEqual(response.status_code, status, response.text[:350])
        return response.json()

    async def test_existing_routes(self):
        await self.fetch("/")
        await self.fetch("/health")
        spec = await self.fetch("/openapi.json")
        self.assertIn("/dishes", spec["paths"])

    async def test_all_cities(self):
        for city in {r["city"] for r in self.restaurants}:
            records = await self.fetch("/restaurants", city=city.lower(), include_closed=True)
            self.assertEqual({r["id"] for r in records},
                             {r["id"] for r in self.restaurants if r["city"] == city})
            self.assertFalse(any("description" in r for r in records))

    async def test_all_menus_and_closures(self):
        for r in self.restaurants:
            menu = await self.fetch(f"/restaurants/{r['id']}/menu")
            self.assertNotIn("description", menu["restaurant"])
            self.assertEqual(menu["closed"], not r["is_open"])
            expected = {d["id"] for d in self.dishes if d["restaurant_id"] == r["id"] and r["is_open"]}
            self.assertEqual({d["id"] for d in menu["items"]}, expected)

    async def test_unknown(self):
        await self.fetch("/restaurants/R999/menu", 404)

    async def test_coordinates(self):
        menu = await self.fetch("/restaurants/R001/menu", lat=13.04221, lng=77.61355)
        self.assertTrue(all(d["eta_minutes"] == d["prep_minutes"] for d in menu["items"]))
        plain = await self.fetch("/restaurants/R001/menu")
        self.assertIsNone(plain["items"][0]["eta_minutes"])

    async def test_validation(self):
        for fields in [dict(max_eta=30), dict(lat=1), dict(lng=3), dict(lat=91,lng=3),
                       dict(exclude="unknown"), dict(quantity=0), dict(min_spice=4,max_spice=1),
                       dict(max_total=-1), dict(diet="vegan"), dict(excldue="egg")]:
            await self.fetch("/dishes", 422, city="Delhi", **fields)

    async def test_budget_boundary(self):
        for cap, expected in [(685,False),(686,True)]:
            result = await self.fetch("/restaurants/R001/menu", quantity=2, max_total=cap)
            self.assertEqual("D0001" in [d["id"] for d in result["items"]], expected)

    async def test_constraints(self):
        result = await self.fetch("/dishes",city="Bengaluru",diet="veg",exclude="peanut",
                                  min_spice=4,max_total=299,max_eta=30,lat=12.9716,lng=77.5946)
        self.assertEqual(result["total"], 4)
        for item in result["items"]:
            self.assertEqual(item["veg_type"], "veg")
            self.assertNotIn("peanut",item["allergens"])
            self.assertLess(item["price"],300)
            self.assertLessEqual(item["eta_minutes"],30)
            self.assertGreaterEqual(item["spice_level"],4)

    async def test_diets_and_exclusions(self):
        for diet in ["egg","nonveg","jain","veg","any"]:
            eligible = {r["id"] for r in self.restaurants if r["city"]=="Mumbai" and r["is_open"]}
            expected = {d["id"] for d in self.dishes if d["restaurant_id"] in eligible
                        and not {"dairy","peanut"}.intersection(d["allergens"])
                        and (diet=="any" or d["veg_type"]==diet or (diet=="jain" and d["jain_friendly"]))}
            ids = []
            for offset in range(0,len(expected)+1,100):
                r = await self.fetch("/dishes",city="Mumbai",diet=diet,exclude=["peanut","dairy"],
                                     limit=100,offset=offset)
                ids.extend(d["id"] for d in r["items"])
            self.assertCountEqual(ids,expected)

    async def test_literal_search(self):
        for text in ["%", "_"]:
            self.assertEqual((await self.fetch("/dishes",city="Pune",q=text))["total"],0)
        rows = await self.fetch("/restaurants",city="Bengaluru",cuisine="south indian",q="chaat hub 1")
        self.assertIn("R001", [r["id"] for r in rows])

    async def test_missing_database(self):
        with patch("twiggy_search.api.DB",Path("missing-db-for-test")):
            await self.fetch("/restaurants",503,city="Delhi")

    async def test_availability_missing_name_and_city(self):
        rows = [d for d in self.dishes if d["restaurant_id"] in
                {r["id"] for r in self.restaurants if r["city"] == "Pune"}]
        open_ids = {r["id"] for r in self.restaurants if r["city"] == "Pune" and r["is_open"]}
        result = await self.fetch("/dishes",city="Pune",q="__no_such_dish__")
        self.assertEqual(result["items"],[])
        evidence = result["availability"]
        self.assertEqual(evidence["first_blocker"],"name_cuisine_restaurant")
        self.assertEqual(evidence["stages"],dict(city=len(rows),open=sum(d["restaurant_id"] in open_ids for d in rows),
            name_cuisine_restaurant=0,diet=0,allergens=0,spice=0,budget=0,eta=0))
        result = await self.fetch("/dishes",city="Nonexistent City")
        self.assertEqual(result["availability"]["first_blocker"],"city")
        self.assertFalse(any(result["availability"]["stages"].values()))

    async def test_availability_budget_and_empty_page(self):
        result = await self.fetch("/dishes",city="Bengaluru",max_total=0)
        self.assertEqual(result["total"],0)
        evidence = result["availability"]
        self.assertEqual(evidence["first_blocker"],"budget")
        self.assertGreater(evidence["stages"]["spice"],0)
        self.assertEqual(evidence["stages"]["budget"],0)
        result = await self.fetch("/dishes",city="Bengaluru",offset=10000)
        self.assertGreater(result["total"],0)
        self.assertEqual(result["items"],[])
        self.assertNotIn("availability",result)

    async def test_availability_eta(self):
        result=await self.fetch("/dishes",city="Bengaluru",lat=0,lng=0,max_eta=1)
        self.assertEqual(result["total"],0)
        self.assertEqual(result["availability"]["first_blocker"],"eta")
        self.assertGreater(result["availability"]["stages"]["budget"],0)
