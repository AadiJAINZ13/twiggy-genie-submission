import os
from pathlib import Path
import shutil
import struct
import subprocess
import unittest
from unittest.mock import patch
import zlib

from .engine import clean_png, recognize, executable, InvalidImage, OCRUnavailable, MAX_BYTES, SIGNATURE

IMAGE = Path(__file__).with_name("demo_menu.png").read_bytes()


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind+data))


def png(w=1,h=1, raw=b"\x00\xff", extra=b""):
    return SIGNATURE+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,0,0,0,0))+extra+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")


class OCRTests(unittest.TestCase):
    def test_valid_fixture(self):
        self.assertEqual(clean_png(clean_png(IMAGE)),clean_png(IMAGE))

    def test_metadata_removed(self):
        data=png(extra=chunk(b"tEXt",b"Private\0secret"))
        self.assertNotIn(b"secret",clean_png(data))

    def test_wrong_type_size_corruption(self):
        for data in (b"GIF89a", IMAGE[:-2], IMAGE+b"x", IMAGE[:25]+b"x"+IMAGE[26:], b"x"*(MAX_BYTES+1)):
            with self.subTest(size=len(data)),self.assertRaises(InvalidImage):
                clean_png(data)

    def test_dimensions_and_animation(self):
        for data in (png(w=2001),png(w=2000,h=2000),png(extra=chunk(b"acTL",b"test"))):
            with self.assertRaises(InvalidImage):
                clean_png(data)

    def test_inflate_limit_and_filter(self):
        for raw in (b"x"*1000000,b"\x05\xff",b""):
            with self.assertRaises(InvalidImage):
                clean_png(png(raw=raw))

    def test_disabled_by_default(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertIsNone(executable())

    def test_public_and_container_disabled(self):
        for variable,value in (("TWIGGY_PUBLIC_ORIGIN","https://example.test"),("TWIGGY_CONTAINER","1")):
            with patch.dict(os.environ,{"TWIGGY_ENABLE_LOCAL_OCR":"1",variable:value},clear=True):
                self.assertIsNone(executable())

    def test_mock_text_truncated_and_no_shell_or_secret(self):
        with patch.dict(os.environ,{"GENIE_API_KEY":"example-secret"}), patch("subprocess.run") as run:
            run.return_value=subprocess.CompletedProcess([],0,b"confirm\x00\n"+b"x"*4000)
            result=recognize(IMAGE,"tesseract")
            self.assertTrue(result["truncated"])
            self.assertEqual(len(result["text"]),3000)
            self.assertTrue(result["text"].startswith("confirm\n"))
            args,kwargs=run.call_args
            self.assertEqual(args[0][0],"tesseract")
            self.assertNotIn("GENIE_API_KEY",kwargs["env"])
            self.assertNotIn("shell",kwargs)
            self.assertEqual(kwargs["timeout"],12)

    def test_engine_unavailable_and_timeout(self):
        with self.assertRaises(OCRUnavailable):
            recognize(IMAGE,None)
        with patch("subprocess.run",side_effect=subprocess.TimeoutExpired("tesseract",12)):
            with self.assertRaises(OCRUnavailable):
                recognize(IMAGE,"tesseract")

    @unittest.skipUnless(shutil.which("tesseract"),"Optional local Tesseract not installed")
    def test_real_english_ocr(self):
        result=recognize(IMAGE,shutil.which("tesseract"))
        self.assertIn("Masala Dosa 120",result["text"])
        self.assertIn("Paneer Tikka 180",result["text"])
        self.assertIn("Veg Thali 150",result["text"])
