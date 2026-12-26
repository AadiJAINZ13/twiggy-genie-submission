"""Lightweight read-only readiness probe; no user data or paths in output."""
import sqlite3
from .storage import read_only, validate_schema, distinct


def ready(catalogue, state):
    try:
        if not distinct(catalogue,state):
            return False
        with read_only(catalogue) as db:
            if db.execute("SELECT 1 FROM dishes LIMIT 1").fetchone() != (1,):
                return False
            if db.execute("SELECT 1 FROM restaurants LIMIT 1").fetchone()!=(1,):
                return False
            if db.execute("SELECT 1 FROM dish_allergens LIMIT 1").fetchone()!=(1,):
                return False
        with read_only(state) as db:
            validate_schema(db)
        return True
    except (sqlite3.Error, OSError, ValueError):
        return False
