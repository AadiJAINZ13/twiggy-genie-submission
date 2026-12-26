import os
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
from unittest.mock import patch
from twiggy_cache.lru import FeatureCache
from twiggy_semantic.rank import (FEATURE_CACHE, catalogue_features, derive_features,
    document, hybrid_rank, words, ALIASES, STOP, CONCEPTS)
from twiggy_graph.graph import graph_rank
from twiggy_graph.test_graph import ROWS


class LRUTests(unittest.TestCase):
    def test_hits_eviction_and_lru(self):
        cache=FeatureCache(2,10)
        cache.get(("a",),lambda:1)
        cache.get(("b",),lambda:2)
        self.assertEqual(cache.get(("a",),lambda:99),1)
        cache.get(("c",),lambda:3)
        self.assertEqual(cache.get(("b",),lambda:22),22)
        self.assertEqual(cache.stats(),dict(entries=2,capacity=2,hits=1,misses=4,evictions=2,expired=0,bypasses=0))

    def test_expiry_is_absolute_not_sliding(self):
        now=[0]
        cache=FeatureCache(2,2,clock=lambda:now[0])
        cache.get(("a",),lambda:1)
        now[0]=1.5
        self.assertEqual(cache.get(("a",),lambda:2),1)
        now[0]=2
        self.assertEqual(cache.get(("a",),lambda:3),3)
        self.assertEqual(cache.stats()["expired"],1)
        now[0]=4
        self.assertEqual(cache.stats()["entries"],0)

    def test_bad_keys_and_disabled_bypass(self):
        cache=FeatureCache(2,10)
        for k in (("a"*161,), {"private":"value"}, (1,), ("a","b","c","d")):
            self.assertEqual(cache.get(k,lambda:1),1)
        self.assertEqual(cache.get(("a",),lambda:2,enabled=False),2)
        self.assertEqual(cache.stats()["entries"],0)
        self.assertEqual(cache.stats()["bypasses"],5)

    def test_error_not_cached_and_clear(self):
        cache=FeatureCache(2,10)
        def fail():raise ValueError("bad")
        with self.assertRaises(ValueError):cache.get(("a",),fail)
        self.assertEqual(cache.stats()["entries"],0)
        self.assertEqual(cache.get(("a",),lambda:1),1)
        cache.clear()
        self.assertEqual(cache.stats()["misses"],0)
        self.assertEqual(cache.stats()["entries"],0)

    def test_thread_safe_single_fill(self):
        cache=FeatureCache(2,10)
        calls=[]
        def compute():calls.append(1);return ("immutable",)
        with ThreadPoolExecutor(max_workers=8) as pool:
            outputs=list(pool.map(lambda _:cache.get(("same",),compute),range(64)))
        self.assertEqual(calls,[1])
        self.assertEqual(outputs,[("immutable",)]*64)
        self.assertEqual(cache.stats()["hits"],63)

    def test_bounds(self):
        for cap,ttl in ((0,1),(4097,1),(True,1),(4,0),(4,float("nan")),(4,3601)):
            with self.assertRaises(ValueError):FeatureCache(cap,ttl)


class FeatureTests(unittest.TestCase):
    def setUp(self):
        FEATURE_CACHE.clear()
        self.addCleanup(FEATURE_CACHE.clear)
        self.enterContext(patch.dict(os.environ,{"TWIGGY_DISABLE_FEATURE_CACHE":"0"}))

    def test_exact_input_change_and_immutable_values(self):
        feature=catalogue_features("Masala Dosa","South Indian")
        self.assertIs(feature,catalogue_features("Masala Dosa","South Indian"))
        self.assertIsNot(feature,catalogue_features("Masala Dosa","Chinese"))
        self.assertIsNot(feature,catalogue_features("Idli","South Indian"))
        with self.assertRaises(FrozenInstanceError):
            feature.name_text="tampered"
        self.assertEqual(FEATURE_CACHE.stats()["hits"],1)

    def test_reference_document(self):
        for name,cuisine in [("Masala Dosa","South Indian"),("Dahi Puri","Street Food"),("SWEETS","Desserts"),("rice",""),("Spring Roll","Chinese")]:
            raw=words(name+" "+cuisine)
            base={ALIASES.get(t,t) for t in raw if t not in STOP}
            joined=" "+" ".join(raw)+" "
            concept={label for label,variants in CONCEPTS.items() if any(" "+alias+" " in joined for alias in variants)}
            expected=Counter({t:2 if t in base else 1 for t in base|concept})
            observed=document(dict(name=name,cuisine=cuisine))
            self.assertEqual(expected,observed)
            observed.clear()
            self.assertEqual(document(dict(name=name,cuisine=cuisine)),expected)

    def test_bypass_parity_both_rankers(self):
        for fn in (hybrid_rank,graph_rank):
            with patch.dict(os.environ,{"TWIGGY_DISABLE_FEATURE_CACHE":"1"}):
                baseline=fn(ROWS,"nashta")
            self.assertEqual(fn(ROWS,"nashta"),baseline)
            self.assertEqual(fn(ROWS[::-1],"nashta"),baseline)

    def test_fresh_values_and_eligible_rows(self):
        for fn in (hybrid_rank,graph_rank):
            fn(ROWS,"nashta")  # warm unrelated eligibility set
            changed={**ROWS[0],"price":150,"subtotal_inr":300,"eta_minutes":23,
                     "rating":3.9,"allergens":["soy"]}
            result=fn([changed],"nashta")
            self.assertEqual(result["total"],1)
            self.assertEqual(result["items"][0]["id"],changed["id"])
            for k in ("price","subtotal_inr","eta_minutes","rating","allergens"):
                self.assertEqual(result["items"][0][k],changed[k])
            self.assertEqual(fn([],"nashta")["items"],[])
            self.assertEqual(fn([{**changed,"name":"Pizza"}],"nashta")["items"],[])

    def test_no_query_or_user_payload_in_cache(self):
        # Account-like fields are deliberately ignored. No query phrase,
        # profile, identifiers, prices or tag data go into a feature key.
        row={**ROWS[0],"profile":"private-profile","account_id":"private-id","description":"private-description"}
        hybrid_rank([row],"nashta")
        self.assertEqual(FEATURE_CACHE.stats()["entries"],1)
        key=next(iter(FEATURE_CACHE._entries))
        self.assertEqual(key,("catalogue-v1",row["name"],row["cuisine"]))

    def test_disabled_no_insert(self):
        with patch.dict(os.environ,{"TWIGGY_DISABLE_FEATURE_CACHE":"1"}):
            self.assertEqual(catalogue_features("Dosa","South Indian"),derive_features("Dosa","South Indian"))
        self.assertEqual(FEATURE_CACHE.stats()["entries"],0)
        self.assertEqual(FEATURE_CACHE.stats()["bypasses"],1)
