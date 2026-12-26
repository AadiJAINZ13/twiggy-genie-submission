import argparse
import asyncio
import getpass
import os
import socket
import sys
import warnings
from dotenv import load_dotenv

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--local",action="store_true",help="Use local rules without a provider")
    parser.add_argument("--port",type=int,default=8010)
    args=parser.parse_args()
    load_dotenv()
    os.environ["PORT"]=str(args.port)
    os.environ["GENIE_USE_LLM"]="0" if args.local else "1"
    with socket.socket() as sock:
        try:sock.bind(("127.0.0.1",args.port))
        except OSError:raise SystemExit("Port already in use. Pass --port 8011.")
    if not args.local:
        from step11.launch import configure,probe
        key=os.getenv("GENIE_API_KEY")
        if not key:
            if not sys.stdin.isatty():raise SystemExit("Provide GENIE_API_KEY in private environment.")
            with warnings.catch_warnings():
                warnings.simplefilter("error",getpass.GetPassWarning)
                key=getpass.getpass("Groq API key (hidden): ")
        print("Groq search text may use up to two model attempts per search; usage may cost money.")
        configure(key)
        asyncio.run(probe())
        print("LLM_CHECK_OK")
    print(f"Open http://127.0.0.1:{args.port}/account")
    from twiggy_deploy.launch import main as deploy
    return deploy([])

if __name__=="__main__":raise SystemExit(main())
