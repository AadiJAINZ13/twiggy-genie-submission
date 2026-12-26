from pathlib import Path
from tempfile import TemporaryDirectory
import asyncio
import json
import unittest
from zipfile import ZipFile

from .finalize import (DATA_SHA, MANIFEST, archive_source, sha, snapshot,
                       validate_extra)


class SourceTests(unittest.TestCase):
    def fixture(self, root, files):
        for name, contents in files.items():
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(contents)
        p = root / MANIFEST
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"sha256": {n:sha(v) for n,v in files.items()}}))

    def test_allowlist_excludes_runtime(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture(root, {"a.py": b"print(1)", ".env.example": b"KEY="})
            (root / ".env").write_text("private")
            (root / "local.db").write_bytes(b"private")
            files = snapshot(root)
            self.assertEqual(set(files), {"a.py", ".env.example", MANIFEST})
            target = root / "source.zip"
            first = archive_source(files, target)
            self.assertEqual(first, archive_source(files, target))
            with ZipFile(target) as z:
                self.assertEqual(set(z.namelist()), set(files))

    def test_rejects_changed(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture(root, {"a.py":b"x"})
            (root / "a.py").write_bytes(b"y")
            with self.assertRaises(ValueError):
                snapshot(root)

    def test_rejects_credential_pattern(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture(root, {"a.py":b"sk-" + b"x"*25})
            with self.assertRaises(ValueError):
                snapshot(root)

    def test_rejects_generated_and_private_paths(self):
        for name in ("release/foo.txt", "evals/results.json", ".env", "private.pem", "data/catalogue.zip"):
            with self.subTest(name=name), TemporaryDirectory() as temp:
                root = Path(temp)
                self.fixture(root, {name:b"x"})
                with self.assertRaises(ValueError):
                    snapshot(root)

    def test_rejects_symlink(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture(root, {"a.py":b"x"})
            (root / "a.py").rename(root / "other.py")
            try:
                (root / "a.py").symlink_to(root / "other.py")
            except OSError:
                self.skipTest("Symlinks unavailable on this system")
            with self.assertRaises(ValueError):
                snapshot(root)


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from twiggy_benchmark.arena import run
        result = asyncio.run(run())
        cls.planner = {"mode":"local only","requested_candidates":["local_rules"],
                       "cases_per_candidate":result["summary"]["cases"],"results":[result]}

    def fixture(self):
        from copy import deepcopy
        sample = {"cases":40,"pass":35,"partial":1,"fail":4,
                  "cases_detail":[{"id":i,"result":"pass" if i<36 else "partial" if i==36 else "fail"}
                                  for i in range(1,41)]}
        evidence = {"sample_evaluation":sample,"local_regression":"passed",
                    "catalogue_audit":"verified","unit_tests_passed":10}
        audit = {"source_integrity":"verified","mode":"local rules","cases":40,"pass":35,"partial":1,"fail":4,
                 "diagnostics":[{**r,"eligible_count":0,"literal_dish":"not exported"} for r in sample["cases_detail"] if r["result"]!="pass"]}
        rank = {"source_sha256":DATA_SHA,"rounds":3,"parity":True,
                "bounded_mixed_workload":{"workers":4,"completed":48,"parity":True},
                "comparisons":{k:{"median_ratio":1.0} for k in
                    ("frontier_all_nondominated_100","frontier_all_nondominated_500","frontier_all_nondominated_1000",
                     "frontier_catalogue_1000","graph_catalogue_18_queries")}}
        return evidence, audit, deepcopy(self.planner), rank

    def test_valid_and_redacted(self):
        out = validate_extra(*self.fixture())
        self.assertEqual(out["sample_nonpass_reason_counts"], {"no_eligible_source_match":5})
        self.assertNotIn("not exported", json.dumps(out))
        self.assertEqual(out["local_planner"]["provider_requests"],0)

    def test_audit_mismatch_is_fatal(self):
        e,a,p,r = self.fixture()
        a["diagnostics"][0]["id"] = 999
        with self.assertRaises(ValueError):
            validate_extra(e,a,p,r)

    def test_provider_result_rejected(self):
        e,a,p,r = self.fixture()
        p["mode"] = "live comparison with local baseline"
        with self.assertRaises(ValueError):
            validate_extra(e,a,p,r)

    def test_bad_rank_parity_rejected(self):
        e,a,p,r = self.fixture()
        r["bounded_mixed_workload"]["parity"] = False
        with self.assertRaises(ValueError):
            validate_extra(e,a,p,r)

    def test_invalid_timing_rejected(self):
        e,a,p,r = self.fixture()
        r["comparisons"]["frontier_catalogue_1000"]["median_ratio"] = float("nan")
        with self.assertRaises(ValueError):
            validate_extra(e,a,p,r)


if __name__ == "__main__":
    unittest.main()
