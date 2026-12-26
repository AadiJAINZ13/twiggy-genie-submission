"""Explicit, per-account saved search. No conversation/checkout persistence."""
import time
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, field_validator

from twiggy_auth import store
from twiggy_auth.app import User, app
from twiggy_genie.planner import Plan, Tag

router = APIRouter(tags=["Saved search memory"])


class SavedPlan(Plan):
    clarify: Literal[""] = ""
    exclude: list[Tag] = Field(default_factory=list, max_length=7)

    @field_validator("q", "restaurant_q", "cuisine")
    @classmethod
    def clean_text(cls, value):
        if any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Use a plain catalogue search phrase")
        return " ".join(value.split())

    @field_validator("exclude")
    @classmethod
    def unique_tags(cls, value):
        return sorted(set(value))


class MemorySave(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    filters: SavedPlan


@router.put("/me/search-memory")
def save_search(body: MemorySave, user: User):
    # Store only typed parameters, never a raw chat transcript, model message,
    # user-supplied owner ID, cart, order, token, location or consent.
    plan = body.filters.model_dump_json(exclude={"clarify"}, exclude_none=True)
    with store.connection() as db:
        db.execute("""INSERT INTO saved_searches(owner, filters, updated_at) VALUES(?,?,?)
                      ON CONFLICT(owner) DO UPDATE SET filters=excluded.filters,
                      updated_at=excluded.updated_at""", (user["id"], plan, int(time.time())))
    return {"saved": True}


@router.get("/me/search-memory")
def get_search(user: User):
    with store.connection() as db:
        row = db.execute("SELECT filters,updated_at FROM saved_searches WHERE owner=?",
                         (user["id"],)).fetchone()
    if row is None:
        return {"filters": None}
    return {"filters": SavedPlan.model_validate_json(row["filters"]).model_dump(
            exclude={"clarify"}, exclude_none=True), "updated_at": row["updated_at"]}


@router.delete("/me/search-memory")
def delete_search(user: User):
    with store.connection() as db:
        cursor = db.execute("DELETE FROM saved_searches WHERE owner=?", (user["id"],))
        return {"deleted": cursor.rowcount == 1}


app.include_router(router)
