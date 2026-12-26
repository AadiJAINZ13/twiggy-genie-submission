from contextlib import closing
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from .config import settings
from .readiness import ready
from .storage import STATE_COLUMNS


class DeployTests(unittest.TestCase):
    def test_local_defaults(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(settings(),(8010,""))

    def test_config_rejects_bad_values(self):
        for key,value in (("PORT","0"),("PORT","abc"),("PORT","65536"),
                          ("TWIGGY_PUBLIC_ORIGIN","http://example.com"),
                          ("TWIGGY_PUBLIC_ORIGIN","https://example.com/path"),
                          ("TWIGGY_PUBLIC_ORIGIN","https://user:pass@example.com"),
                          ("TWIGGY_PUBLIC_ORIGIN","https://example.com:bad"),
                          ("WEB_CONCURRENCY","2"),("GENIE_USE_LLM","yes")):
            with self.subTest(key=key,value=value),patch.dict(os.environ,{key:value},clear=True):
                with self.assertRaises(RuntimeError):
                    settings()

    def test_live_config_without_network(self):
        config=dict(GENIE_USE_LLM="1",GENIE_API_KEY="test_key",GENIE_MODEL="test_model",
                    GENIE_CHAT_URL="https://example.com/chat",TWIGGY_PUBLIC_ORIGIN="https://example.com/")
        with patch.dict(os.environ,config,clear=True):
            self.assertEqual(settings(),(8010,"https://example.com"))
            os.environ["GENIE_API_KEY"]=""
            with self.assertRaises(RuntimeError) as result:
                settings()
            self.assertNotIn("test_key",str(result.exception))

    def test_readiness_missing_and_invalid_state(self):
        with TemporaryDirectory() as temp:
            missing=Path(temp)/"missing.sqlite3"
            self.assertFalse(ready(missing,missing))
            self.assertFalse(missing.exists())
            cat=Path(temp)/"catalogue.sqlite3"
            state=Path(temp)/"state.sqlite3"
            with closing(sqlite3.connect(cat)) as db, db:
                for table in ("dishes","restaurants","dish_allergens"):
                    db.execute(f"CREATE TABLE {table}(id INTEGER)")
                for table in ("dishes","restaurants","dish_allergens"):
                    db.execute(f"INSERT INTO {table} VALUES (1)")
            self.assertFalse(ready(cat,state))
            self.assertFalse(state.exists())
            with closing(sqlite3.connect(state)) as db, db:
                for table,columns in STATE_COLUMNS.items():
                    db.execute(f"CREATE TABLE {table}("+",".join(c+" TEXT" for c in columns)+")")
            self.assertTrue(ready(cat,state))
            with closing(sqlite3.connect(state)) as db, db:
                db.execute("DROP TABLE carts")
            self.assertFalse(ready(cat,state))

    def test_container_contract(self):
        root=Path(__file__).resolve().parents[1]
        docker=(root/"Dockerfile").read_text()
        compose=(root/"compose.yaml").read_text()
        ignore=(root/".dockerignore").read_text()
        self.assertIn("USER genie",docker)
        self.assertIn("twiggy_deploy.health",docker)
        self.assertIn("twiggy_deploy.launch",docker)
        self.assertNotIn("COPY . .",docker)
        self.assertIn("genie_state:/state",compose)
        self.assertIn("127.0.0.1:8010:8010",compose)
        self.assertIn("read_only: true",compose)
        self.assertIn(".env",ignore.splitlines())
        self.assertIn("**/*.sqlite*",ignore)
