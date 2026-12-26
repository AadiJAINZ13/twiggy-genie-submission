"""Mocked provider outage with actual MCP transport; no external model calls."""
import asyncio
from unittest.mock import patch,AsyncMock
from twiggy_mcp import check
from twiggy_catalog.__main__ import read_source
from twiggy_genie.planner import ProviderUnavailable
from .run import case


async def exercise(url):
    restaurants,dishes,_=read_source()
    menus={d["id"]:d for d in dishes}
    shops={r["id"]:r for r in restaurants}
    # Independent synthetic intent, not an evaluator-specific product rule.
    row={"id":"synthetic","profile":{"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":300},
         "text":"spicy veg under 300 within 30 minutes no peanuts","expect":{"no_allergen":"peanut","max_total":300,"confirm_before_order":True}}
    with patch("twiggy_genie.planner.model_plan",AsyncMock(side_effect=ProviderUnavailable("rate_limit",429))):
        strict=await case(url,row,menus,shops,True)
        hybrid=await case(url,row,menus,shops,True,True)
    assert strict["result"]=="fail" and not strict["placed"]
    assert strict["provider_issue"]["category"]=="rate_limit"
    assert hybrid["result"]=="pass" and hybrid["placed"]
    assert hybrid["planner_mode"]=="local_fallback" and hybrid["provider_issue"]["status"]==429
    print("PASS: simulated provider outage; strict failure recorded, explicit hybrid retry validated through MCP checkout")


if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("PROVIDER_RECOVERY_CHECK_OK")
