import asyncio
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import httpx
from starlette.responses import JSONResponse
from .http import BoundedHTTP
from .repo import has_secret,suspicious_path,scan


class HTTPTests(unittest.IsolatedAsyncioTestCase):
    async def test_chunked_and_declared_limit(self):
        calls=[]
        async def target(scope,receive,send):
            data=await receive()
            calls.append(data["body"])
            await JSONResponse({"ok":True})(scope,receive,send)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=BoundedHTTP(target,8)),
                                     base_url="http://test") as client:
            good=await client.post("/",content=b"12345678")
            self.assertEqual(good.status_code,200)
            self.assertEqual(good.headers["x-frame-options"],"DENY")
            self.assertEqual(good.headers["cache-control"],"no-store")
            self.assertEqual((await client.post("/",content=b"123456789")).status_code,413)
            async def chunks():
                yield b"12345"
                yield b"6789"
            self.assertEqual((await client.post("/",content=chunks())).status_code,413)
            self.assertEqual((await client.post("/",content=b"123",headers={"content-length":"4"})).status_code,400)
            self.assertEqual((await client.post("/",content=b"abc",headers={"content-encoding":"gzip"})).status_code,415)
        self.assertEqual(calls,[b"12345678"])

    async def test_multiple_content_lengths(self):
        async def target(scope,receive,send):
            self.fail("Malformed framing reached target")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=BoundedHTTP(target)),
                                     base_url="http://test") as client:
            response=await client.post("/",content=b"1",headers=[("content-length","1"),("content-length","2")])
            self.assertEqual(response.status_code,400)

    async def test_validation_does_not_echo_unknown_field(self):
        from twiggy_auth.app import app
        marker="private_marker_"+"not_a_real_key"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as client:
            r=await client.post("/auth/login",json={"username":"alice","password":"my_private_password",marker:"secret"})
            self.assertEqual(r.status_code,422)
            self.assertNotIn(marker,r.text)
            self.assertNotIn("my_private_password",r.text)


class RepoTests(unittest.TestCase):
    def test_path_and_pattern_policy(self):
        for name in (".env","data/users.sqlite3","test.db-wal","secret.pem","raw.zip","evals/live_diagnostics.json"):
            self.assertTrue(suspicious_path(name))
        self.assertFalse(suspicious_path(".env.example"))
        self.assertTrue(has_secret(b"gsk_"+b"A"*32))
        self.assertTrue(has_secret(b"sk-"+b"B"*30))
        self.assertFalse(has_secret(b"GENIE_API_KEY="))

    @unittest.skipUnless(shutil.which("git"),"Git executable unavailable")
    def test_index_and_reachable_history(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            def git(*args):
                subprocess.run(["git","-C",temp,*args],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            git("init","-q")
            git("config","user.name","Test")
            git("config","user.email","test@example.invalid")
            (root/".gitignore").write_text(".env\n")
            (root/".env").write_text("ignored private value")
            p=root/"source.py"
            p.write_text("print('safe')\n")
            git("add",".gitignore","source.py")
            git("commit","-qm","safe")
            self.assertEqual(scan(root)[0],[])
            # Stage a fake key, then replace the working copy.
            p.write_bytes(b"gsk_"+b"A"*32)
            git("add","source.py")
            p.write_text("print('safe')\n")
            self.assertIn("credential-like content",scan(root)[0])
            git("commit","-qm","synthetic secret fixture")
            git("add","source.py")
            git("commit","-qm","remove fixture")
            self.assertIn("credential-like content",scan(root)[0])
            (root/"private.db").write_text("synthetic")
            git("add","private.db")
            self.assertIn("private or disallowed path",scan(root)[0])
            git("commit","-qm","synthetic private path")
            git("rm","-q","private.db")
            git("commit","-qm","remove private path")
            self.assertIn("private path in reachable history",scan(root)[0])
