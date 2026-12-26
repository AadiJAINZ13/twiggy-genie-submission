import asyncio
import json
import unittest
from unittest.mock import patch
from contextlib import asynccontextmanager
from twiggy_analytics.metrics import Metrics
from twiggy_web import app as web

def record(m, **values):
    defaults=dict(elapsed_ms=100,tools=[],planner="not_used",model_route={},
                  provider_error=False,interrupted=False,no_matches=False,new_order=False)
    m.record(**(defaults|values))


class MetricsTests(unittest.TestCase):
    def test_empty(self):
        a=Metrics().snapshot()
        self.assertEqual(a["turns"],0)
        self.assertIsNone(a["median_ms"])
        self.assertIsNone(a["p95_ms"])

    def test_percentiles_and_rolling_window(self):
        m=Metrics()
        for i in range(1,102):
            record(m,elapsed_ms=i,new_order=i==1)
        a=m.snapshot()
        self.assertEqual((a["turns"],a["median_ms"],a["p95_ms"]),(100,51.5,96))
        self.assertEqual(a["simulated_orders_observed"],0)

    def test_counts_and_privacy(self):
        m=Metrics()
        record(m,tools=[("search_dishes","done",10),("search_dishes","failed",30),("get_cart","done",5),
                        ("private prompt","done",10)],planner="live_backup",provider_error=False,
               model_route={"attempts":[{"model":"secret","outcome":"provider_server","text":"private prompt"},
                                        {"outcome":"schema_valid"}]},new_order=True)
        record(m,planner="provider_error",provider_error=True,interrupted=True,no_matches=True)
        a=m.snapshot()
        self.assertEqual((a["tool_calls"],a["tool_failures"],a["backup_turns"],a["provider_errors"]),(3,1,1,1))
        self.assertEqual((a["agents"][0]["agent"],a["agents"][0]["mean_ms"]),("Search",20))
        self.assertEqual(a["model_candidate_outcomes"],{"provider_server":1,"schema_valid":1})
        self.assertEqual((a["simulated_orders_observed"],a["interrupted_turns"],a["no_matches"]),(1,1,1))
        self.assertNotIn("private prompt",json.dumps(m._turns[0]))
        self.assertNotIn("secret",json.dumps(a))
        self.assertEqual(Metrics().snapshot()["turns"],0)

    def test_snapshot_does_not_mutate_history(self):
        m=Metrics()
        record(m,tools=[("get_cart","done",10)])
        a=m.snapshot()
        a["agents"][0]["calls"]=999
        self.assertEqual(m.snapshot()["agents"][0]["calls"],1)


class InterruptedTests(unittest.IsolatedAsyncioTestCase):
    async def test_connection_failure_has_no_stale_model_counts(self):
        @asynccontextmanager
        async def unavailable(*args):
            raise RuntimeError("private backend error")
            yield
        bot=web.LiveGenie(None,12.9,77.5)
        bot.planner_mode="live_backup"
        bot.model_route={"attempts":[{"outcome":"schema_valid"}]}
        bot.provider_issue={"category":"network"}
        session=web.Conversation("unused-token",bot,999)
        q=asyncio.Queue()
        with patch.object(web,"connect",unavailable):
            await web.run_turn(session,"private text",q)
        events=[q.get_nowait() for _ in range(q.qsize())]
        self.assertIn("problem",events[0])
        report=events[1]["analytics"]
        self.assertEqual(report["interrupted_turns"],1)
        self.assertEqual(report["backup_turns"],0)
        self.assertEqual(report["provider_errors"],0)
        self.assertEqual(report["model_candidate_outcomes"],{})
        self.assertNotIn("private",json.dumps(events))
        self.assertIsNone(events[-1])
