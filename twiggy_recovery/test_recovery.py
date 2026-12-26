import asyncio
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch,AsyncMock
import httpx
from twiggy_genie.agent import Genie
from twiggy_recovery.policy import dispatch_with_policy, READ_ONLY
from twiggy_recovery.sql import reconcile
from twiggy_agent_eval.cases import BASE,CART,VIEW,ORDER,FOUND


def result(data,error=False):
    return SimpleNamespace(structuredContent=data,isError=error)


class PolicyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch("twiggy_recovery.policy.RETRY_DELAY",0))
        self.retries=0
        self.uncertain=[]

    def retry(self):
        self.retries+=1

    def unknown(self,name,args):
        self.uncertain.append(name)

    async def run_policy(self,tool,send):
        return await dispatch_with_policy(send,tool,{},self.retry,self.unknown)

    async def test_transient_read_retried_once(self):
        rpc=AsyncMock(side_effect=[httpx.ReadTimeout("private"),result(FOUND)])
        self.assertEqual((await self.run_policy("search_dishes",rpc)).structuredContent,FOUND)
        self.assertEqual(rpc.await_count,2)
        self.assertEqual(self.retries,1)

    async def test_503_retry_and_ceiling(self):
        rpc=AsyncMock(return_value=result({"status":503},True))
        self.assertTrue((await self.run_policy("get_cart",rpc)).isError)
        self.assertEqual(rpc.await_count,2)

    async def test_429_and_409_never_retried(self):
        for status in (401,403,409,422,429):
            rpc=AsyncMock(return_value=result({"status":status},True))
            await self.run_policy("search_dishes",rpc)
            self.assertEqual(rpc.await_count,1)
        self.assertEqual(self.retries,0)

    async def test_no_write_or_unknown_retry(self):
        for tool in ("add_to_cart","update_cart","clear_cart","add_meal","swap_cart","preview_order","cancel_preview",
                     "place_order","recover_checkout","record_feedback","clear_feedback","save_search_memory","delete_search_memory","unknown"):
            self.assertNotIn(tool,READ_ONLY)
            rpc=AsyncMock(side_effect=TimeoutError)
            with self.assertRaises(TimeoutError):
                await self.run_policy(tool,rpc)
            self.assertEqual(rpc.await_count,1)
            self.assertIn(tool,self.uncertain)
        self.assertEqual(self.retries,0)

    async def test_cancelled_read_not_retried_write_marked(self):
        for name in ("get_cart","place_order"):
            rpc=AsyncMock(side_effect=asyncio.CancelledError)
            with self.assertRaises(asyncio.CancelledError):
                await self.run_policy(name,rpc)
            self.assertEqual(rpc.await_count,1)
        self.assertEqual(self.uncertain,["place_order"])

    async def test_timeout_is_bounded(self):
        async def slow(*args,**kwargs):
            await asyncio.sleep(10)
        with patch("twiggy_recovery.policy.READ_TIMEOUT",.01):
            with self.assertRaises(TimeoutError):
                await self.run_policy("get_cart",slow)
        self.assertEqual(self.retries,1)


class AgentTests(unittest.IsolatedAsyncioTestCase):
    def make(self,rpc):
        g=Genie(SimpleNamespace(call_tool=AsyncMock(side_effect=rpc)),12.97,77.59)
        g.quote=VIEW.copy()
        g.filters=BASE.copy()
        g.remembered=(1,[("D001",1,120)])
        return g

    async def test_lost_receipt_confirm_never_replayed(self):
        async def rpc(name,args):
            if name=="place_order":raise httpx.ReadTimeout("lost response")
            if name=="recover_checkout":
                self.assertEqual(args,{"quote_id":"fixture-quote"})
                return result({"resolution":"placed","order":ORDER})
            raise AssertionError(name)
        g=self.make(rpc)
        self.assertIn("recover checkout",await g.turn("confirm"))
        self.assertEqual(g.trace,["place_order"])
        self.assertIsNone(g.quote)
        self.assertTrue(g.recovery_quote)
        for cmd in ("confirm","confirm again","clear","new search","add 1","preview"):
            self.assertIn("uncertain",await g.turn(cmd))
            self.assertEqual(g.trace,[])
        self.assertIn("Recovered existing",await g.turn("recover checkout"))
        self.assertEqual(g.trace,["recover_checkout"])
        self.assertIsNone(g.recovery_quote)
        self.assertEqual(g.order_id,ORDER["order_id"])
        self.assertEqual(g.client.call_tool.await_count,2)

    async def test_recovery_not_placed_and_invalid_result(self):
        calls=iter([result({"status":503},True),result({"resolution":"unknown"}),result({"resolution":"not_placed"})])
        g=self.make(lambda *a:next(calls))
        self.assertIn("uncertain",await g.turn("confirm"))
        self.assertIn("invalid",await g.turn("recover checkout"))
        self.assertTrue(g.recovery_quote)
        self.assertIn("exact quote revoked",await g.turn("recover checkout"))
        self.assertIsNone(g.recovery_quote)
        self.assertIsNone(g.order_id)
        self.assertIsNone(g.remembered)

    async def test_cancellation_during_write_holds_quote(self):
        async def interrupted(*a):
            raise asyncio.CancelledError
        g=self.make(interrupted)
        with self.assertRaises(asyncio.CancelledError):
            await g.turn("confirm")
        self.assertEqual(g.router.route,"observe")
        self.assertIsNotNone(g.recovery_quote)
        self.assertIn("uncertain",await g.turn("confirm"))
        self.assertEqual(g.client.call_tool.await_count,1)

    async def test_malformed_receipt_fails_closed(self):
        for receipt in ({}, {"requires_second_confirmation":True,"quote_id":"fixture-quote","total_inr":120,"confirmation_challenge":7}, {"order_id":"x","status":"placed","total_inr":999}):
            g=self.make(lambda *a:result(receipt))
            self.assertIn("recover checkout", (await g.turn("confirm")).lower())
            self.assertIsNotNone(g.recovery_quote)
            self.assertIsNone(g.quote)

    async def test_cart_write_unknown_invalidates_selection(self):
        def rpc(name,args):
            if name=="get_cart":return result({"items":[],"revision":0,"total_inr":0})
            if name=="add_to_cart":return result({"status":503,"error":"Service unavailable"},True)
            raise AssertionError(name)
        g=self.make(rpc);g.quote=None;g.remembered=None;g.options=FOUND["items"]
        await g.turn("add 1")
        self.assertEqual(g.trace,["get_cart","add_to_cart"])
        self.assertFalse(g.filters)
        self.assertFalse(g.options)
        self.assertIsNone(g.remembered)
        self.assertIn("Preview first",await g.turn("confirm"))

    async def test_read_retry_traced_and_preserves_arguments(self):
        rpc=AsyncMock(side_effect=[result({"status":503},True),result(FOUND)])
        g=Genie(SimpleNamespace(call_tool=rpc),12.97,77.59)
        with patch("twiggy_recovery.policy.RETRY_DELAY",0):
            self.assertIn("Search:",await g.turn("veg dosa under 300"))
        self.assertEqual(g.trace,["search_dishes","search_dishes"])
        self.assertEqual(g.read_retries,1)
        self.assertEqual(rpc.await_args_list[0],rpc.await_args_list[1])


class SQLiteTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/"recovery.db"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE orders(owner TEXT, quote_id TEXT UNIQUE, id TEXT);
                CREATE TABLE checkout_quotes(owner TEXT, quote_id TEXT UNIQUE);
                CREATE TABLE checkout_confirmations(owner TEXT, quote_id TEXT UNIQUE);
                INSERT INTO checkout_quotes VALUES ('alice','A'),('bob','B');
                INSERT INTO checkout_confirmations VALUES ('alice','A'),('bob','B');
            """)

    def read(self,sql):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute(sql).fetchall()

    def resolve(self,owner,key):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            return reconcile(db,owner,key)

    def test_revoke_only_exact_owner_quote(self):
        self.assertIsNone(self.resolve("bob","A"))
        self.assertEqual(len(self.read("SELECT * FROM checkout_quotes")),2)
        self.assertIsNone(self.resolve("alice","A"))
        self.assertIsNone(self.resolve("alice","A"))
        self.assertEqual(self.read("SELECT * FROM checkout_quotes"),[("bob","B")])
        self.assertEqual(self.read("SELECT * FROM checkout_confirmations"),[("bob","B")])

    def test_committed_receipt_only_to_owner(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO orders VALUES ('alice','A','order')")
        self.assertIsNone(self.resolve("bob","A"))
        self.assertEqual(self.resolve("alice","A"),("alice","A","order"))
        self.assertEqual(self.resolve("alice","A"),("alice","A","order"))
        self.assertEqual(len(self.read("SELECT * FROM orders")),1)

    def test_late_confirm_observes_revoked_quote(self):
        # Model the same BEGIN IMMEDIATE used by production confirm, in
        # an independent database without any catalogue or account data.
        self.assertIsNone(self.resolve("alice","A"))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            found=db.execute("SELECT * FROM checkout_quotes WHERE owner='alice' AND quote_id='A'").fetchone()
            self.assertIsNone(found)
        self.assertEqual(self.read("SELECT * FROM orders"),[])
