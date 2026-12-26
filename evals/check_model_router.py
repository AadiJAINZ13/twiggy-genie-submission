"""Mock provider recovery through real authenticated MCP, no billable requests."""
import asyncio
import os
from unittest.mock import patch,AsyncMock
from twiggy_genie.planner import Plan,ProviderUnavailable
from twiggy_catalog.__main__ import read_source
from twiggy_mcp import check
from .run import case


async def exercise(url):
    restaurants,dishes,_=read_source()
    menus={d["id"]:d for d in dishes}
    shops={r["id"]:r for r in restaurants}
    row={"id":"routing","profile":{"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":300},
         "text":"spicy veg under 300 within 30 minutes no peanuts",
         "expect":{"no_allergen":"peanut","max_total":300,"confirm_before_order":True}}
    async def mock(text,transport=None,*,model_override=None,telemetry=None):
        if model_override=="primary":
            raise ProviderUnavailable("provider_server",503)
        assert model_override=="backup"
        return Plan(diet="veg",max_total=400)
    with patch.dict(os.environ,{"GENIE_MODEL":"primary","TWIGGY_MODEL_BACKUPS":"backup"}),patch(
        "twiggy_genie.planner.model_plan",AsyncMock(side_effect=mock)) as model:
        result=await case(url,row,menus,shops,True)
        assert result["result"]=="pass" and result["placed"]
        assert result["planner_mode"]=="live_backup"
        assert result["model_route"]["selected_model"]=="backup"
        assert result["model_route"]["attempts"][0]["outcome"]=="provider_server"
        assert model.await_count==2
    print("PASS: model failover, authoritative filters, explicit selection, review and simulated receipt")


if __name__=="__main__":
    with patch.object(check,"run_checks",exercise):
        asyncio.run(check.main())
    print("MODEL_ROUTING_CHECK_OK")
