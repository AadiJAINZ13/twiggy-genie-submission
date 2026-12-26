"""Capability boundaries, route lifecycle, and mocked provider isolation."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock,patch
from twiggy_genie.agent import Genie
from twiggy_genie.planner import Blocked,Plan
from twiggy_genie.orchestrator import Orchestrator,ROUTES,TOOL_OWNERS,SPECIALISTS
from twiggy_mcp.app import TOOLS


class RouterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client=SimpleNamespace(call_tool=AsyncMock(return_value=SimpleNamespace(
            structuredContent={"items":[],"total_inr":0},isError=False)))

    def test_every_tool_has_one_owner(self):
        self.assertEqual(set(TOOLS),set(TOOL_OWNERS))
        self.assertEqual(sum(len(w.tools) for w in SPECIALISTS),len(TOOLS))
        self.assertEqual([r for r,tools in ROUTES.items() if "place_order" in tools],["confirm"])

    async def test_route_capabilities_fail_before_transport(self):
        for route,tools in ROUTES.items():
            router=Orchestrator()
            if route!="observe":
                router.begin()
                if route!="guard":
                    router.select(route)
            for name in list(TOOLS)+["unknown"]:
                if name in tools or (route!="observe" and name=="cancel_preview"):
                    self.assertIs(router.authorize(name),TOOL_OWNERS[name])
                else:
                    with self.assertRaises(Blocked):
                        await router.dispatch(self.client,name,{})
        self.client.call_tool.assert_not_awaited()

    async def test_worker_scope_and_route_lifecycle(self):
        router=Orchestrator()
        router.begin()
        router.select("search")
        with self.assertRaises(Blocked):router.select("confirm")
        with self.assertRaises(Blocked):router.begin()
        with self.assertRaises(Blocked):
            await TOOL_OWNERS["search_dishes"].invoke(self.client,"place_order",{})
        await router.dispatch(self.client,"search_dishes",{})
        self.assertEqual(router.events,[dict(agent="Search",tool="search_dishes",route="search",state="done")])
        router.end()
        self.assertEqual(router.last_route,"search")
        with self.assertRaises(Blocked):
            await router.dispatch(self.client,"place_order",{})

    async def test_model_never_selects_write_route(self):
        g=Genie(self.client,12.9716,77.5946,use_model=True)
        with patch("twiggy_genie.planner.model_plan",AsyncMock(return_value=Plan(diet="veg"))) as model:
            await g.turn("order veg under 300")
            model.assert_awaited_once()
        self.assertEqual(g.router.last_route,"search")
        self.assertEqual(g.trace,["search_dishes"])
        self.assertEqual(g.router.events[0]["agent"],"Search")
        self.assertIsNone(g.order_id)
        self.client.call_tool.reset_mock()
        await g.turn("confirm")
        self.assertEqual(g.router.last_route,"confirm")
        self.client.call_tool.assert_not_awaited()
        with self.assertRaises(Blocked):
            await g.call("place_order")

    async def test_failed_transport_releases_route(self):
        g=Genie(self.client,12.9716,77.5946)
        self.client.call_tool.side_effect=RuntimeError("transport failed")
        with self.assertRaises(RuntimeError):
            await g.turn("veg under 300")
        self.assertEqual(g.router.route,"observe")
        self.assertEqual(g.router.events[-1]["state"],"failed")
        self.client.call_tool.side_effect=None
        await g.turn("cart")
        self.assertEqual(g.router.last_route,"cart")
