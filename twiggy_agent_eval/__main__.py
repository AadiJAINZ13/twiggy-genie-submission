"""Run scripted agent scenarios and generate a deterministic evidence report."""
import asyncio
import json
from pathlib import Path
from .runner import run, passed


def main():
    report=asyncio.run(run())
    path=Path(__file__).resolve().parents[1]/"evals"/"agent_trajectory_local.json"
    path.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(report["summary"],indent=2))
    for case in report["results"]:
        if not case["passed"]:
            print(case["id"],[(r["turn"],r["failures"]) for r in case["turns"] if not r["passed"]])
    print("AGENT_EVAL_OK" if passed(report) else "AGENT_EVAL_FAILED")
    return 0 if passed(report) else 1


if __name__=="__main__":
    raise SystemExit(main())
