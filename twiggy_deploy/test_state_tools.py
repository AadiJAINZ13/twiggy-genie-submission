"""Temporary SQLite fixtures only: no real user DB, credentials or network."""
import os
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import closing
from .storage import STATE_COLUMNS, state_path, preflight_storage, validate_schema
from .state_tools import copy_state, EPHEMERAL
from .config import settings, bind_host
from .readiness import ready


def fixture(path):
    with closing(sqlite3.connect(path)) as db,db:
        for table,columns in STATE_COLUMNS.items():
            db.execute(f"CREATE TABLE {table}("+",".join(c+" TEXT" for c in columns)+")")
            db.execute(f"INSERT INTO {table} VALUES ("+",".join("?" for _ in columns)+")",
                       tuple(f"fixture-{i}" for i in range(len(columns))))


def count(path,table):
    with closing(sqlite3.connect(path)) as db:
        return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.src=self.root/"source.sqlite3"
        fixture(self.src)

    def test_snapshot_preserves_durable_state_and_revokes_consent(self):
        output=self.root/"backup.sqlite3"
        self.assertTrue(copy_state(self.src,output)["snapshot_verified"])
        for table in STATE_COLUMNS:
            self.assertEqual(count(self.src,table),1)
            self.assertEqual(count(output,table),0 if table in EPHEMERAL else 1)
        self.assertFalse(Path(str(output)+"-wal").exists())
        self.assertFalse(Path(str(output)+"-shm").exists())
        if os.name!="nt":
            self.assertEqual(output.stat().st_mode & 0o777,0o600)

    def test_restore_new_from_backup(self):
        backup=self.root/"backup.sqlite3"; restored=self.root/"restored.sqlite3"
        copy_state(self.src,backup);copy_state(backup,restored)
        self.assertEqual(count(restored,"orders"),1)
        self.assertEqual(count(restored,"sessions"),0)
        self.assertEqual(count(restored,"checkout_quotes"),0)

    def test_refuses_overwrite_and_same_source(self):
        dest=self.root/"existing.sqlite3";dest.write_bytes(b"unchanged")
        for target in (dest,self.src):
            with self.assertRaises(ValueError):copy_state(self.src,target)
        self.assertEqual(dest.read_bytes(),b"unchanged")
        self.assertEqual(count(self.src,"orders"),1)

    def test_unknown_schema_and_missing_source(self):
        wrong=self.root/"wrong.sqlite3"
        with closing(sqlite3.connect(wrong)) as d,d:
            d.execute("CREATE TABLE unrelated(id INTEGER)")
        output=self.root/"new.sqlite3"
        for src in (wrong,self.root/"missing.sqlite3"):
            with self.assertRaises(ValueError):copy_state(src,output)
            self.assertFalse(output.exists())

    def test_database_with_incompatible_columns(self):
        wrong=self.root/"wrong.sqlite3"
        with closing(sqlite3.connect(wrong)) as d,d:
            d.execute("CREATE TABLE users(id INTEGER)")
        with self.assertRaises(RuntimeError):preflight_storage(wrong)

    def test_state_path_refuses_catalogue_and_alias(self):
        with patch.dict(os.environ,{"TWIGGY_USER_DB":str(self.src)}):
            with self.assertRaises(RuntimeError):state_path(self.src)
        alias=self.root/"alias.sqlite3"
        try:os.link(self.src,alias)
        except OSError:return
        with patch.dict(os.environ,{"TWIGGY_USER_DB":str(alias)}):
            with self.assertRaises(RuntimeError):state_path(self.src)

    def test_preflight_new_storage_no_state_created(self):
        path=self.root/"new"/"users.sqlite3"
        preflight_storage(path)
        self.assertTrue(path.parent.is_dir())
        self.assertFalse(path.exists())
        self.assertEqual(list(path.parent.iterdir()),[])

    def test_preflight_existing_does_not_modify(self):
        before=self.src.read_bytes()
        preflight_storage(self.src)
        self.assertEqual(self.src.read_bytes(),before)

    def test_preflight_allows_partial_known_schema(self):
        path=self.root/"older.sqlite3"
        with closing(sqlite3.connect(path)) as db,db:
            db.execute("CREATE TABLE users(id TEXT,username TEXT,password_hash TEXT,profile TEXT)")
        preflight_storage(path)
        with closing(sqlite3.connect(path)) as db:
            with self.assertRaises(ValueError):validate_schema(db,complete=True)

    def test_refuses_snapshot_with_missing_parent(self):
        target=self.root/"missing"/"new.sqlite3"
        with self.assertRaises(ValueError):copy_state(self.src,target)
        self.assertFalse(target.parent.exists())

    def test_source_wal_snapshot_includes_committed_rows(self):
        with closing(sqlite3.connect(self.src)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            with db:
                db.execute("INSERT INTO orders VALUES (?,?,?,?,?)",("second","owner","quote","created","snapshot"))
            target=self.root/"backup.sqlite3"
            copy_state(self.src,target)
            self.assertEqual(count(target,"orders"),2)
            self.assertEqual(count(self.src,"sessions"),1)

    def test_readiness_fails_for_incomplete_schema(self):
        cat=self.root/"catalogue.sqlite3"
        with closing(sqlite3.connect(cat)) as db,db:
            for t in ("dishes","restaurants","dish_allergens"):
                db.execute(f"CREATE TABLE {t}(id TEXT)")
                db.execute(f"INSERT INTO {t} VALUES ('fixture')")
        self.assertTrue(ready(cat,self.src))
        with closing(sqlite3.connect(self.src)) as db,db:
            db.execute("DROP TABLE checkout_confirmations")
        self.assertFalse(ready(cat,self.src))
        self.assertFalse(ready(cat,cat))

    def test_restore_destination_symlink_rejected(self):
        target=self.root/"target.sqlite3"
        link=self.root/"link.sqlite3"
        try:link.symlink_to(target)
        except OSError:self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):copy_state(self.src,link)
        self.assertFalse(target.exists())


class BindTests(unittest.TestCase):
    def test_public_origin_does_not_open_host_binding(self):
        with patch.dict(os.environ,{"TWIGGY_PUBLIC_ORIGIN":"https://demo.example"},clear=True):
            self.assertEqual(settings(),(8010,"https://demo.example"))
            self.assertEqual(bind_host(),"127.0.0.1")

    def test_container_binding_explicit(self):
        with patch.dict(os.environ,{"TWIGGY_CONTAINER":"1"},clear=True):
            self.assertEqual(bind_host(),"0.0.0.0")

    def test_invalid_container_mode(self):
        with patch.dict(os.environ,{"TWIGGY_CONTAINER":"maybe"},clear=True):
            with self.assertRaises(RuntimeError):settings()
