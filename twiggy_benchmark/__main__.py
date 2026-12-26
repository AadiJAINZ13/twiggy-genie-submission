"""Offline by default; optional explicitly authorized Groq-only comparison."""
import argparse
import asyncio
import getpass
import json
import os
from pathlib import Path
import sys
import warnings

from .arena import MODELS,URL,run
from .cases import CASES


async def execute(args):
    results=[await run(limit=args.limit)]
    if args.live:
        os.environ["GENIE_CHAT_URL"]=URL
        for model in args.models:
            result=await run(model,limit=args.limit)
            results.append(result)
            if result["stopped"]:
                print("Provider stopped; remaining candidates not contacted.",flush=True)
                break
    report=dict(mode="live comparison with local baseline" if args.live else "local only",
        requested_candidates=["local_rules",*(args.models if args.live else [])],
        cases_per_candidate=args.limit or len(CASES),results=results,
        notice="Hand-authored parser cases, not official checkout sample score. No checkout or tool execution.")
    out=Path("evals/benchmark_live.json" if args.live else "evals/benchmark_local.json")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    for result in results:
        print(result["candidate"],json.dumps(result["summary"],sort_keys=True))
    print("BENCHMARK_COMPLETE" if args.live else "BENCHMARK_LOCAL_OK")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--allow-provider",action="store_true")
    parser.add_argument("--limit",type=int,choices=range(1,len(CASES)+1))
    parser.add_argument("--models",choices=MODELS,nargs="+",default=list(MODELS))
    args=parser.parse_args()
    if not args.live and args.allow_provider:
        parser.error("--allow-provider requires --live")
    if args.live:
        if not args.allow_provider:
            parser.error("Live benchmarks send test prompts to Groq and may incur costs; pass --allow-provider to authorize.")
        args.limit=args.limit or 8
        args.models=list(dict.fromkeys(args.models))
        print(f"At most {args.limit*len(args.models)} Groq requests; no automatic retries or purchases.")
        key=os.getenv("GENIE_API_KEY")
        if not key:
            if not sys.stdin.isatty():
                parser.error("Use an interactive terminal or a private GENIE_API_KEY environment variable.")
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error",getpass.GetPassWarning)
                    key=getpass.getpass("Groq API key (hidden): ")
            except getpass.GetPassWarning:
                parser.error("Cannot hide input; use a normal terminal.")
        if not key:
            parser.error("Missing key.")
        os.environ["GENIE_API_KEY"]=key
    asyncio.run(execute(args))


if __name__=="__main__":
    main()
