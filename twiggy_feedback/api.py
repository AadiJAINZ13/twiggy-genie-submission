"""Explicit feedback writes to the signed-in user's own bounded state."""
import time
from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field,field_validator
from sqlalchemy import select
from twiggy_auth import store
from twiggy_auth.app import User,app
from twiggy_catalog.models import Dish,Restaurant
from twiggy_mcp.policy import menu_params
from twiggy_search.api import Database,Filters,Allergen,matches
from twiggy_explain.evidence import attach
from twiggy_recommend.rank import dish_type
from .rank import rank,MAX_FEEDBACK

router=APIRouter(tags=["Explicit preference feedback"])

class FeedbackWrite(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    dish_id:str=Field(pattern=r"^D[0-9]{4}$")
    vote:Literal["like","dislike"]
    confirmed:bool
    @field_validator("confirmed")
    @classmethod
    def consent(cls,v):
        if v is not True:
            raise ValueError("Explicit feedback approval required.")
        return v

class FeedbackClear(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    confirmed:bool
    @field_validator("confirmed")
    @classmethod
    def consent(cls,v):
        if v is not True:
            raise ValueError("Explicit deletion approval required.")
        return v

class FeedbackRequest(Filters):
    model_config=ConfigDict(extra="forbid",strict=True,allow_inf_nan=False,str_strip_whitespace=True)
    exclude:list[Allergen]=Field(default_factory=list,max_length=7)
    limit:int=Field(10,ge=1,le=20)

@router.put("/me/feedback")
def record(body:FeedbackWrite,user:User,db:Database):
    profile=user["profile"]
    effective=Filters(**menu_params(Filters().model_dump(exclude_none=True),profile))
    q=select(Dish,Restaurant).join(Restaurant).where(Dish.id==body.dish_id,Restaurant.city==profile.city,Restaurant.is_open.is_(True))
    if not matches(db,q,effective):
        raise HTTPException(422,"Dish no longer eligible for your profile.")
    with store.connection() as conn:
        conn.execute("""INSERT INTO dish_feedback(owner,dish_id,vote,updated_at) VALUES(?,?,?,?)
                        ON CONFLICT(owner,dish_id) DO UPDATE SET vote=excluded.vote,updated_at=excluded.updated_at""",
                     (user["id"],body.dish_id,1 if body.vote=="like" else -1,time.time_ns()))
        conn.execute("""DELETE FROM dish_feedback WHERE owner=? AND dish_id NOT IN
                        (SELECT dish_id FROM dish_feedback WHERE owner=? ORDER BY updated_at DESC,dish_id LIMIT ?)""",
                     (user["id"],user["id"],MAX_FEEDBACK))
    return {"recorded":True,"dish_id":body.dish_id,"vote":body.vote}

@router.post("/me/feedback/clear")
def clear(body:FeedbackClear,user:User):
    with store.connection() as conn:
        count=conn.execute("DELETE FROM dish_feedback WHERE owner=?",(user["id"],)).rowcount
    return {"deleted":count}

@router.post("/me/feedback/recommendations")
def recommendations(body:FeedbackRequest,user:User,db:Database):
    profile=user["profile"]
    effective=Filters(**menu_params(body.model_dump(exclude={"limit"},exclude_none=True),profile))
    rows=matches(db,select(Dish,Restaurant).join(Restaurant).where(
        Restaurant.city==profile.city,Restaurant.is_open.is_(True)),effective)
    with store.connection() as conn:
        votes={r["dish_id"]:r["vote"] for r in conn.execute(
            "SELECT dish_id,vote FROM dish_feedback WHERE owner=? ORDER BY updated_at DESC,dish_id LIMIT ?",
            (user["id"],MAX_FEEDBACK))}
    families={did:dish_type(name) for did,name in db.execute(select(Dish.id,Dish.name).where(Dish.id.in_(votes)))} if votes else {}
    # A stale catalogue ID cannot influence recommendations.
    votes={did:v for did,v in votes.items() if did in families}
    result=rank(rows,votes,families,body.limit)
    attach(result["items"],effective,profile.city,"Explicit feedback + catalogue rating" if votes else "Catalogue rating (no feedback)")
    return {**result,"mode":"feedback" if votes else "feedback_cold_start","feedback_count":len(votes),
            "notice":"Explicit feedback affects ranking only after hard filters. Not model training or allergy/nutrition evidence."}
app.include_router(router)
