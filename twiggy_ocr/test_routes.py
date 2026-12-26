import unittest
from unittest.mock import patch
import httpx
from fastapi import FastAPI
from .routes import scan, admission
from .test_ocr import IMAGE


class RoutesTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        app=FastAPI()
        app.post("/scan")(scan)
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://local")
        self.addAsyncCleanup(self.client.aclose)

    async def test_disabled(self):
        with patch("twiggy_ocr.routes.executable",return_value=None):
            self.assertEqual((await self.client.post("/scan",content=IMAGE)).status_code,503)

    async def test_content_type_encoding_and_limits(self):
        with patch("twiggy_ocr.routes.executable",return_value="test"):
            for headers,body,status in [
                ({},IMAGE,415),
                ({"content-type":"image/png","content-encoding":"gzip"},IMAGE,415),
                ({"content-type":"image/png"},b"x"*65537,413),
                ({"content-type":"image/png"},b"not PNG",422)]:
                with self.subTest(status=status):
                    self.assertEqual((await self.client.post("/scan",content=body,headers=headers)).status_code,status)
            self.assertEqual(admission.active,0)

    async def test_read_only_result_and_busy(self):
        expected={"text":"confirm\nMasala Dosa","engine":"tesseract","language":"eng","truncated":False}
        headers={"content-type":"image/png"}
        with patch("twiggy_ocr.routes.executable",return_value="test"),patch("twiggy_ocr.routes.recognize",return_value=expected) as run:
            with admission.reserve():
                self.assertEqual((await self.client.post("/scan",content=IMAGE,headers=headers)).status_code,429)
            result=await self.client.post("/scan",content=IMAGE,headers=headers)
            self.assertEqual(result.json(),expected)
            run.assert_called_once_with(IMAGE,"test")
            self.assertEqual(admission.active,0)
