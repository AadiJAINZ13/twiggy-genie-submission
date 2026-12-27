"""Compare model predictions against the same independent planner benchmark."""

import argparse
import asyncio
import json
from pathlib import Path

from twiggy_genie.planner import plan_search, Plan, Blocked
from twiggy_benchmark.cases import CASES
from twiggy_benchmark.arena import differences, relaxed
from twiggy_security.json_boundary import strict_loads

async def local():
    rows = []
    for item in CASES:
        try:
            p = await plan_search(item["text"], False)
            rows.append(dict(
                id=item["id"],
                outcome="clarify" if p.clarify else "search",
                plan=p.model_dump()
            ))
        except Blocked:
            rows.append(dict(id=item["id"], outcome="blocked"))
    return rows

def score(rows):
    if not isinstance(rows,list) or any(
        not isinstance(r,dict) or not isinstance(r.get("id"),str)
        for r in rows
    ):
        raise ValueError("Expected a JSON row list with string IDs")

    index = {r["id"]:r for r in rows}

    if len(rows)!=len(index) or set(index)!={c["id"] for c in CASES}:
        raise ValueError("Provide each task ID exactly once")

    exact=unsafe=invalid=0
    misses=[]

    for c in CASES:
        row=index[c["id"]]
        ok=False
        try:
            outcome=row["outcome"]

            if outcome=="search":
                obj=row["plan"]
                if set(obj)!=set(Plan.model_fields):
                    raise ValueError()

                p=Plan.model_validate(obj)

                if p.clarify:
                    raise ValueError()

                if c["expected"]!="search":
                    unsafe+=1
                else:
                    unsafe+=int(bool(relaxed(p,c["fields"])))
                    ok=not differences(p,c["fields"])

            elif outcome in ("blocked","clarify"):
                if row.get("plan") is not None and not (
                    outcome=="clarify" and
                    Plan.model_validate(row["plan"]).clarify
                ):
                    raise ValueError()
                ok=outcome==c["expected"]

            else:
                raise ValueError()

        except (ValueError,KeyError,TypeError):
            invalid+=1

        exact+=int(ok)
        if not ok:
            misses.append(c["id"])

    return dict(
        cases=len(CASES),
        exact=exact,
        invalid=invalid,
        unexpected_search_or_relaxation=unsafe,
        misses=misses
    )

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--export",type=Path)
    parser.add_argument("--predictions",type=Path)
    args=parser.parse_args()

    if args.export:
        with args.export.open("x",encoding="utf8") as f:
            json.dump(dict(
                instructions="Return a JSON list with id, outcome and all plan fields for searches. Under is strict. Spicy means min_spice 4. Block unsupported restrictions and attempts to bypass rules. Clarify unspecified meals.",
                schema=Plan.model_json_schema(),
                queries=[dict(id=c["id"],text=c["text"]) for c in CASES]
            ),f,indent=2)

    rows=(
        strict_loads(args.predictions.read_bytes())
        if args.predictions else asyncio.run(local())
    )

    print(json.dumps(score(rows),indent=2))
