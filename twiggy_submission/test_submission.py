import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from .check import forbidden,verify_manifest,summarize


class SubmissionTests(unittest.TestCase):
    def test_manifest_detects_changed_and_missing_source(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            p=root/"source.py"
            p.write_bytes(b"hello")
            manifest={"source.py":hashlib.sha256(b"hello").hexdigest()}
            self.assertEqual(verify_manifest(root,manifest),1)
            p.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify_manifest(root,manifest)
            p.unlink()
            with self.assertRaises(ValueError):
                verify_manifest(root,manifest)

    def test_unsafe_paths(self):
        for file in (".env","data/users.sqlite3","tmp/key.log","private.zip",".git/config"):
            self.assertTrue(forbidden(file))
        self.assertFalse(forbidden(".env.example"))
        with TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                verify_manifest(Path(temp),{"../outside.py":"bad"})

    def test_sample_counts(self):
        report=dict(mode="local rules",cases=40,results=[
            dict(id=i,result="pass" if i<35 else "partial" if i==35 else "fail",placed=i<17)
            for i in range(40)],**{"pass":35,"partial":1,"fail":4},simulated_orders=17)
        result=summarize(report)
        self.assertEqual(result["full_pass_percent"],87.5)
        report["pass"]=40
        with self.assertRaises(ValueError):
            summarize(report)


class ProgressTests(unittest.TestCase):
    def test_utf8_and_real_exit_status(self):
        from .check import capture_regression
        import sys
        from unittest.mock import patch
        with TemporaryDirectory() as temp, patch("builtins.print") as emit:
            code, out = capture_regression([sys.executable, "-c",
                "import os; print('CHECK_STEP 1/1: sample'); print('order → done'); assert os.environ['GENIE_USE_LLM']=='0'"], Path(temp))
            self.assertEqual(code,0)
            self.assertIn("order → done",out)
            emit.assert_called_once_with("CHECK_STEP 1/1: sample",flush=True)
            code, out = capture_regression([sys.executable, "-c","raise SystemExit(7)"],Path(temp))
            self.assertEqual(code,7)
