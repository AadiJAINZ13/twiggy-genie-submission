"""Deployment state-path validation and private SQLite schema checks."""
import os
import sqlite3
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
CATALOGUE=ROOT/"data"/"twiggy_v1.sqlite3"
DEFAULT_STATE=ROOT/"data"/"twiggy_users.sqlite3"

STATE_COLUMNS={
    "users":("id","username","password_hash","profile"),
    "sessions":("digest","user_id","expires"),
    "saved_searches":("owner","filters","updated_at"),
    "dish_feedback":("owner","dish_id","vote","updated_at"),
    "carts":("owner","revision","quantities"),
    "checkout_quotes":("owner","quote_id","expires","snapshot","profile"),
    "checkout_confirmations":("owner","quote_id","challenge"),
    "orders":("id","owner","quote_id","created","snapshot"),
}


def distinct(a,b):
    a,b=Path(a).resolve(),Path(b).resolve()
    return a!=b and not (a.exists() and b.exists() and a.samefile(b))


def state_path(catalogue=CATALOGUE):
    try:
        raw=os.getenv("TWIGGY_USER_DB",str(DEFAULT_STATE))
        if not raw.strip():
            raise ValueError()
        path=Path(raw).expanduser().resolve()
        if not distinct(path,catalogue) or (path.exists() and not path.is_file()):
            raise ValueError()
        return path
    except (OSError,ValueError,RuntimeError):
        raise RuntimeError("TWIGGY_USER_DB must identify a separate state database file.") from None


def read_only(path):
    return closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,timeout=2))


def validate_schema(db, *, complete=True, integrity=False):
    """Only the known application schema; permit missing tables for startup migration."""
    db.execute("PRAGMA trusted_schema=OFF")
    objects=db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
    tables={name for kind,name in objects if kind=="table"}
    if any(kind not in ("table","index") for kind,_ in objects):
        raise ValueError("Unexpected database schema")
    if not tables.issubset(STATE_COLUMNS) or (complete and tables!=set(STATE_COLUMNS)):
        raise ValueError("Unexpected database schema")
    for table in tables:
        columns={row[1] for row in db.execute(f"PRAGMA table_info({table})")}
        if not set(STATE_COLUMNS[table]).issubset(columns):
            raise ValueError("Unexpected database columns")
    if integrity:
        if db.execute("PRAGMA quick_check").fetchall()!=[("ok",)]:
            raise ValueError("Database integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("Database foreign key check failed")


def preflight_storage(path):
    """Verify a writable state directory without creating/replacing the DB itself."""
    try:
        path=Path(path)
        path.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(prefix=".twiggy-probe-",dir=path.parent) as folder:
            probe=Path(folder)/"probe.db"
            with closing(sqlite3.connect(probe)) as db,db:
                db.execute("CREATE TABLE probe(value INTEGER)")
                db.execute("INSERT INTO probe VALUES (1)")
        if path.exists():
            with read_only(path) as db:
                validate_schema(db,complete=False,integrity=True)
            # Check the actual file can be opened for writing; no mutations.
            with path.open("r+b"):
                pass
    except (OSError,sqlite3.Error,ValueError):
        raise RuntimeError("TWIGGY_USER_DB state storage unavailable or incompatible.") from None
