"""Optional live provider evaluation. Never invoked by local regression checks."""
import argparse
import asyncio
import getpass
import os
import sys
import warnings
from pathlib import Path


async def evaluate(key, output, hybrid=False):
    if not __debug__:raise SystemExit("Run with assertions enabled")
    from step11.launch import configure,probe
    from evals.run import run
    configure(key)
    startup={}
    await probe(evaluation_status=startup)
    if startup["passed"]:
        print("LIVE_PROVIDER_STARTUP_OK")
    await run(output,True,hybrid,startup_probe=startup)


def main():
    parser=argparse.ArgumentParser(description="Send public sample search prompts to Groq; up to two model attempts per search; usage may cost money.")
    parser.add_argument("--allow-provider",action="store_true",help="Explicitly authorize the provider requests")
    parser.add_argument("--hybrid",action="store_true",help="Explicitly allow simulated user retry with local rules after provider errors; separately scored.")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if not args.allow_provider:
        parser.error("Pass --allow-provider only if you accept external requests and potential charges.")
    if args.output is None:
        args.output=Path("evals/hybrid_results.json" if args.hybrid else "evals/live_diagnostics.json")
    if args.output.resolve()==Path("evals/results.json").resolve() or (args.hybrid and args.output.name in ("live_results.json","live_diagnostics.json")):
        parser.error("Keep live and local results separate.")
    key=os.getenv("GENIE_API_KEY")
    if not key:
        if not sys.stdin.isatty():
            raise SystemExit("Use an interactive terminal or private GENIE_API_KEY environment variable.")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error",getpass.GetPassWarning)
                key=getpass.getpass("Groq API key (hidden): ")
        except getpass.GetPassWarning:
            raise SystemExit("Cannot hide input. Use a normal terminal.") from None
    asyncio.run(evaluate(key,args.output,args.hybrid))


if __name__=="__main__":
    main()
