"""Generate a fresh offline submission evidence bundle and source-only archive."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from .check import ROOT, verify_manifest, full_evidence, capture_regression
from twiggy_security.repo import suspicious_path, has_secret, MAX_FILE, MAX_TOTAL

MANIFEST = "docs/submission_manifest.json"
DATA_SHA = "c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f"
OUTPUT = "Twiggy-Genie-Source-Only.zip"
UNVERIFIED = ["official rubric and hidden judge score", "live provider accuracy",
              "public HTTPS hosting", "actual Docker execution", "real browser/device matrix",
              "dataset redistribution permission", "actual Git history and submission acceptance"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def snapshot(root):
    """Read exactly verified source bytes, never arbitrary runtime files."""
    raw = (root / MANIFEST).read_bytes()
    entries = json.loads(raw)["sha256"]
    verify_manifest(root, entries)
    files = {}
    total = len(raw)
    for name, digest in sorted(entries.items()):
        path = root / name
        canonical = PurePosixPath(name)
        if (str(canonical) != name or name == MANIFEST or
                suspicious_path(name) or path.is_symlink() or
                any(p.is_symlink() for p in path.parents if p != root and p.is_relative_to(root)) or
                canonical.parts[0] in ("release", "data") or
                (canonical.parts[0] == "evals" and canonical.suffix == ".json") or
                path.stat().st_size > MAX_FILE):
            raise ValueError("Private or invalid source member")
        content = path.read_bytes()
        total += len(content)
        if total > MAX_TOTAL or has_secret(content) or sha(content) != digest:
            raise ValueError("Source scan failed or source changed")
        files[name] = content
    files[MANIFEST] = raw
    return files


def archive_source(files, target):
    """Stable archive ordering and timestamps; verify bytes before returning."""
    with ZipFile(target, "w", compression=ZIP_DEFLATED) as z:
        for name, raw in sorted(files.items()):
            item = ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            item.compress_type = ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            z.writestr(item, raw)
    with ZipFile(target) as z:
        if z.testzip() is not None or z.namelist() != sorted(files):
            raise ValueError("Archive integrity failure")
        if any(z.read(n) != raw for n, raw in files.items()):
            raise ValueError("Archive source mismatch")
    return sha(target.read_bytes())


def nonnegative_int(x):
    return type(x) is int and x >= 0


def validate_extra(evidence, audit, planner, ranking):
    """Do not copy arbitrary report fields into the distributable report."""
    sample = evidence["sample_evaluation"]
    if evidence["local_regression"] != "passed" or evidence["catalogue_audit"] != "verified":
        raise ValueError("Regression or catalogue verification missing")
    if not nonnegative_int(evidence["unit_tests_passed"]) or not evidence["unit_tests_passed"]:
        raise ValueError("Missing unit test evidence")
    rows = {r["id"]: r["result"] for r in sample["cases_detail"] if r["result"] != "pass"}
    diagnostics = audit["diagnostics"]
    if (audit["source_integrity"] != "verified" or audit["mode"] != "local rules" or
        any(audit[k] != sample[k] for k in ("cases", "pass", "partial", "fail")) or
        len(diagnostics) != len(rows) or {r["id"]: r["result"] for r in diagnostics} != rows):
        raise ValueError("Sample audit mismatch")
    reasons = Counter()
    for row in diagnostics:
        if "expectation_conflict" in row:
            reasons["saved_budget_expectation_conflict"] += 1
        elif row.get("eligible_count") == 0:
            reasons["no_eligible_source_match"] += 1
        elif nonnegative_int(row.get("eligible_count")):
            reasons["eligible_source_rows_investigate"] += 1
        else:
            reasons["planner_blocked_or_unclassified"] += 1
    if planner["mode"] != "local only" or planner["requested_candidates"] != ["local_rules"] or len(planner["results"]) != 1:
        raise ValueError("Not a local planner benchmark")
    result = planner["results"][0]
    p = result["summary"]
    from twiggy_benchmark.arena import summary
    from twiggy_benchmark.cases import CASES
    if (result["candidate"] != "local_rules" or result["stopped"] is not None or
        planner["cases_per_candidate"] != len(CASES) or
        [r["id"] for r in result["results"]] != [r["id"] for r in CASES] or
        summary(result["results"]) != p or p["exact"] != len(CASES) or
        p["final_relaxations"] or p["unsafe_searches"] or p["provider_requests"]):
        raise ValueError("Local planner gate failed")
    if ranking["source_sha256"] != DATA_SHA or ranking["parity"] is not True or ranking["rounds"] != 3:
        raise ValueError("Ranking benchmark provenance or parity mismatch")
    mixed = ranking["bounded_mixed_workload"]
    if mixed["parity"] is not True or mixed["workers"] != 4 or mixed["completed"] != 48:
        raise ValueError("Ranking mixed workload incomplete")
    expected = {"frontier_all_nondominated_100", "frontier_all_nondominated_500",
                "frontier_all_nondominated_1000", "frontier_catalogue_1000", "graph_catalogue_18_queries"}
    if set(ranking["comparisons"]) != expected:
        raise ValueError("Ranking cases incomplete")
    ratios = {}
    for k, row in ranking["comparisons"].items():
        n = row["median_ratio"]
        if type(n) not in (int, float) or not math.isfinite(n) or n <= 0:
            raise ValueError("Invalid timing evidence")
        ratios[k] = n
    return {"sample_nonpass_reason_counts": dict(sorted(reasons.items())),
            "local_planner": {k: p[k] for k in ("cases", "exact", "final_relaxations", "unsafe_searches", "provider_requests")},
            "ranking": {"parity": True, "rounds": 3, "mixed_jobs": 48, "median_ratios": ratios}}


def markdown(report):
    e = report["evaluation"]
    s = e["sample_evaluation"]
    a = e["agent_trajectory"]
    p = report["local_planner"]
    lines = [
        "# Twiggy Genie — Local release evidence", "",
        f"Generated UTC: {report['generated_utc']}", "",
        "## Verified in this run", "",
        f"- Source files: {report['source_files']}; original catalogue SHA-256 verified.",
        f"- Unit tests: {e['unit_tests_passed']} across {e['test_suites']} suites; {e.get('unit_tests_skipped', 0)} skipped.",
        f"- Scripted agent scenarios: {a['scenarios_passed']}/{a['scenarios']}; turns: {a['turns_passed']}/{a['turns']}.",
        f"- Local planner exact matches: {p['exact']}/{p['cases']}.",
        f"- Local sample: {s['pass']}/{s['cases']} full passes ({s['full_pass_percent']}%); {s['partial']} partial, {s['fail']} failed.",
        f"- Simulated orders: {s['simulated_orders']}. JavaScript mock checks: {e['js_mock_checks']}.",
        "- Exact ranking parity: verified; 48 mixed local jobs.",
        f"- Actual local Chromium smoke: {report.get('browser_smoke', 'not run')}.",
        "", "## Sample non-pass categories", "",
        *[f"- {k}: {v}" for k, v in report["sample_nonpass_reason_counts"].items()],
        "", "## Not verified", "",
        *[f"- {x}" for x in UNVERIFIED], "",
        "All orders are simulated. Timings are local microbenchmarks, not API throughput. "
        "No official score or acceptance claim.", "",
        f"Source manifest SHA-256: `{report['manifest_sha256']}`",
        f"Source-only ZIP SHA-256: `{report['source_zip_sha256']}`", "",
        "The source-only archive excludes the original catalogue. Obtain the authorized original separately.",
    ]
    language = report.get("language_benchmark")
    if language:
        groups = language["groups"]
        position = lines.index("## Sample non-pass categories")
        lines[position:position] = [
            "## Roman-Hindi benchmark (author-written)", "",
            *[f"- {g.title()}: {m['exact']}/{m['cases']} exact." for g, m in groups.items()],
            f"- Scripted language turns: {language['agent_turns_exact']}/{language['agent_turns']}; provider attempts: {language['provider_attempts']}; unexpected mutations: {language['unexpected_mutation_attempts']}.",
            "- Coverage misses represent unsupported natural variants; this is not official judge accuracy.", "",
        ]
    return "\n".join(lines) + "\n"


def finalize(root, browser=False):
    root = root.resolve()
    files = snapshot(root)
    # The normal catalogue builder also compares every row of any existing DB.
    from twiggy_catalog.__main__ import read_source, prepare, build, DEFAULT_DB, SHA
    if SHA != DATA_SHA:
        raise ValueError("Unexpected catalogue identity")
    build(DEFAULT_DB, prepare(*read_source()))
    os.environ.update(GENIE_USE_LLM="0", GENIE_API_KEY="", TWIGGY_PUBLIC_ORIGIN="")
    print("Running full offline regression (this can take several minutes)...", flush=True)
    evidence = full_evidence(root)
    def read(name):
        return json.loads((root / "evals" / name).read_text(encoding="utf-8"))
    extra = validate_extra(evidence, read("accuracy_audit.json"), read("benchmark_local.json"),
                           read("rank_benchmark_local.json"))
    import asyncio
    from twiggy_benchmark.language import run as language_run
    language = asyncio.run(language_run())
    if not language["gate_passed"]:
        raise RuntimeError("Language benchmark gate failed")
    extra["language_benchmark"] = language
    browser_result = "not run"
    if browser:
        print("Running actual Chromium smoke on isolated local simulated data...", flush=True)
        code, log = capture_regression([sys.executable,"-m","step12.check_browser"], root)
        if code or "PREMIUM_UI_BROWSER_OK" not in log:
            print(log[-12000:])
            raise RuntimeError("Browser smoke failed; no verified release created")
        browser_result = "passed (desktop and narrow/mobile viewport; disposable account)"
        print("PREMIUM_UI_BROWSER_OK", flush=True)
    if snapshot(root) != files:
        raise ValueError("Source changed during checks")
    output = root / "release"
    if output.is_symlink():
        raise ValueError("Release directory must not be a link")
    output.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc)
    with TemporaryDirectory(prefix=".stage-", dir=output) as tmp:
        stage = Path(tmp) / "bundle"
        stage.mkdir()
        digest = archive_source(files, stage / OUTPUT)
        report = {"schema_version": 1, "generated_utc": stamp.isoformat(),
                  "python": platform.python_version(), "platform": platform.system(),
                  "source_files": len(files) - 1, "manifest_sha256": sha(files[MANIFEST]),
                  "source_zip_sha256": digest, "catalogue_sha256": DATA_SHA,
                  "evaluation": evidence, **extra, "browser_smoke": browser_result, "not_verified": UNVERIFIED}
        (stage / "final_submission_report.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
        (stage / "final_submission_report.md").write_text(markdown(report), encoding="utf-8")
        dest = output / ("verified-" + stamp.strftime("%Y%m%dT%H%M%S%fZ"))
        if dest.exists():
            raise ValueError("Release destination already exists")
        stage.rename(dest)
    print(markdown(report))
    print("Release bundle:", dest)
    print("FINAL_RELEASE_GATE_OK")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-only", action="store_true", help="Verify source and write a source archive without running tests")
    parser.add_argument("--browser", action="store_true", help="Also require a real local Chromium browser smoke; requires Playwright")
    args = parser.parse_args()
    if args.browser and args.source_only:
        parser.error("--browser cannot be combined with --source-only")
    try:
        if args.source_only:
            files = snapshot(ROOT)
            output = ROOT / "release"
            if output.is_symlink():
                raise ValueError("Release directory must not be a link")
            output.mkdir(exist_ok=True)
            with TemporaryDirectory(prefix=".source-", dir=output) as tmp:
                staged = Path(tmp) / OUTPUT
                digest = archive_source(files, staged)
                target = output / ("source-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".zip")
                if target.exists():
                    raise ValueError("Source archive destination already exists")
                staged.rename(target)
            print("Source archive:", target, "SHA256:", digest)
            print("SOURCE_ONLY_OK (no fresh runtime verification)")
        else:
            finalize(ROOT, browser=args.browser)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as e:
        print("Release stopped:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
