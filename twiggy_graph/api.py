"""Authenticated read-only knowledge graph discovery; catalogue filters first."""
from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from twiggy_auth.app import app, User
from twiggy_catalog.models import Dish, Restaurant
from twiggy_mcp.policy import menu_params
from twiggy_search.api import Database, Filters, matches
from twiggy_semantic.api import SemanticRequest
from twiggy_explain.evidence import attach
from .graph import graph_rank

router=APIRouter(tags=["Food knowledge graph"])

class GraphRequest(SemanticRequest):
    """Same strict input constraints as semantic discovery."""

@router.post("/me/graph-discover")
def discover(body:GraphRequest,user:User,db:Database):
    profile=user["profile"]
    effective=Filters(**menu_params(body.model_dump(exclude={"phrase","limit"},exclude_none=True),profile))
    query=select(Dish,Restaurant).join(Restaurant).where(
        Restaurant.city==profile.city,Restaurant.is_open.is_(True))
    rows=matches(db,query,effective)
    cuisines=dict(db.execute(select(Restaurant.id,Restaurant.cuisine).where(
        Restaurant.city==profile.city,Restaurant.is_open.is_(True))).all())
    for row in rows:
        row["cuisine"]=cuisines[row["restaurant_id"]]
    try:
        result=graph_rank(rows,body.phrase,body.limit)
    except ValueError as error:
        raise HTTPException(422,str(error)) from error
    attach(result["items"],effective,profile.city,"Graph: shortest path, curated-edge count, rating, price, ETA")
    return {**result,"mode":"local typed food knowledge graph",
            "notice":"Curated links are retrieval associations, not ingredient facts. Catalogue tags are not an allergy guarantee. No LLM generation."}

app.include_router(router)
