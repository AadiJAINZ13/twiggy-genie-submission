"""Verify packaged source and optionally regenerate evidence using offline tests."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"docs"/"submission_manifest.json"


def forbidden(name):
    p=PurePosixPath(name)
    lower=p.name.lower()
    return (any(part in (".git",".venv","__pycache__","node_modules","data") for part in p.parts)
            or (lower.startswith(".env") and lower!=".env.example")
            or lower.endswith((".zip",".log",".pyc",".db",".sqlite",".sqlite3"))
            or ".sqlite3-" in lower or ".db-" in lower
            or lower in ("live_results.json","live_diagnostics.json","hybrid_results.json","benchmark_live.json","agent_trajectory_local.json","cache_benchmark_local.json","rank_benchmark_local.json"))


def verify_manifest(root, entries):
    if not isinstance(entries,dict) or not entries:
        raise ValueError("Missing source manifest")
    for name, digest in entries.items():
        p=PurePosixPath(name)
        if p.is_absolute() or ".." in p.parts or "\\" in name or forbidden(name):
            raise ValueError("Unsafe path in manifest")
        path=root.joinpath(*p.parts)
        if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Missing source file: {name}")
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError(f"Source changed: {name}")
    return len(entries)


def summarize(report):
    rows=report["results"]
    if report.get("mode")!="local rules" or len(rows)!=40 or len({r["id"] for r in rows})!=40:
        raise ValueError("Not the complete local sample report")
    counts=Counter(r["result"] for r in rows)
    if set(counts)-{"pass","partial","fail"} or any(counts[k]!=report[k] for k in ("pass","partial","fail")):
        raise ValueError("Inconsistent results")
    if report["cases"]!=40 or sum(bool(r["placed"]) for r in rows)!=report["simulated_orders"]:
        raise ValueError("Inconsistent order count")
    return {"mode":"local rules","cases":40,"pass":counts["pass"],"partial":counts["partial"],
            "fail":counts["fail"],"simulated_orders":report["simulated_orders"],
            "full_pass_percent":counts["pass"]*100/40,
            "cases_detail":[{"id":r["id"],"result":r["result"],"placed":bool(r["placed"])} for r in rows]}


def capture_regression(command, root):
    """UTF-8 on Windows pipes and visible progress; preserve real exit status."""
    env=dict(os.environ,PYTHONUTF8="1",PYTHONIOENCODING="utf-8",
             PYTHONUNBUFFERED="1",GENIE_USE_LLM="0",GENIE_API_KEY="")
    with subprocess.Popen(command,cwd=root,stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT,text=True,encoding="utf-8",
                          errors="replace",env=env) as proc:
        lines=[]
        for line in proc.stdout:
            lines.append(line)
            if line.startswith("CHECK_STEP "):
                print(line.rstrip(),flush=True)
        return proc.wait(), "".join(lines)


def full_evidence(root):
    code, stdout=capture_regression([sys.executable,"check_all.py"],root)
    if code or "FINAL_CHECKS_COMPLETE" not in stdout:
        print(stdout[-12000:])
        raise RuntimeError("Regression failed; evidence not generated")
    counts=[int(n) for n in re.findall(r"^Ran (\d+) tests? in ",stdout,re.M)]
    skipped=sum(int(n) for n in re.findall(r"^OK \(skipped=(\d+)\)",stdout,re.M))
    report=summarize(json.loads((root/"evals/results.json").read_text(encoding="utf-8")))
    audit=json.loads((root/"evals/accuracy_audit.json").read_text(encoding="utf-8"))
    if audit.get("source_integrity")!="verified":
        raise ValueError("Catalogue audit not verified")
    if any(audit[k]!=report[k] for k in ("cases","pass","partial","fail")):
        raise ValueError("Audit/sample mismatch")
    from twiggy_agent_eval.runner import passed as trajectory_passed, summarize as trajectory_summary
    trajectory=json.loads((root/"evals/agent_trajectory_local.json").read_text(encoding="utf-8"))
    if ("AGENT_EVAL_OK" not in stdout or not trajectory_passed(trajectory)
            or any(trajectory["summary"][k]!=v for k,v in trajectory_summary(trajectory["results"]).items())):
        raise ValueError("Agent trajectory evidence inconsistent")
    evidence={"agent_trajectory":trajectory["summary"],"unit_tests_passed":sum(counts)-skipped,"unit_tests_skipped":skipped,"test_suites":len(counts),
        "local_regression":"passed","catalogue_audit":"verified",
        "js_mock_checks":"passed" if "UI_RENDER_CHECK_OK" in stdout and "VOICE_CHECK_OK" in stdout else "not run",
        "sample_evaluation":report,
        "not_verified":["hidden judge tests","current live LLM accuracy","public hosting/TLS","actual Docker container","real browser/device matrix"],
        "notice":"Local sample evaluation only; orders are simulated. Not an official score."}
    target=root/"evals"/"submission_evidence.json"
    target.write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")
    return evidence


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full",action="store_true",help="Rerun all offline tests and generate local evidence")
    args=parser.parse_args()
    try:
        manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
        n=verify_manifest(ROOT,manifest["sha256"])
        from twiggy_catalog.__main__ import read_source,prepare,build,DEFAULT_DB
        catalogue=build(DEFAULT_DB,prepare(*read_source()))
        print(f"PASS: {n} packaged source files; catalogue {catalogue}")
        if args.full:
            print("Running offline regression; no provider calls",flush=True)
            evidence=full_evidence(ROOT)
            print(json.dumps({k:v for k,v in evidence.items() if k!="sample_evaluation"}))
            print(json.dumps({k:v for k,v in evidence["sample_evaluation"].items() if k!="cases_detail"}))
        print("SUBMISSION_CHECK_OK")
    except (OSError,ValueError,RuntimeError) as error:
        print(str(error),file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
