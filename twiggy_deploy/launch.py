"""Single-worker deployment launch, with source catalogue verification."""
import argparse
import os
import sys
from dotenv import load_dotenv
from .config import settings, bind_host
from .storage import state_path, preflight_storage


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only",action="store_true",help="Validate local deployment inputs without starting server or probing provider")
    args=parser.parse_args(argv)
    load_dotenv()
    try:
        port, public = settings()
        path=state_path()
        preflight_storage(path)
        os.environ["TWIGGY_USER_DB"]=str(path)
        from twiggy_catalog.__main__ import read_source, prepare, build, DEFAULT_DB
        build(DEFAULT_DB, prepare(*read_source()))
        from twiggy_concurrency.limits import configured_limit
        configured_limit("TWIGGY_MAX_ACTIVE_CHATS",8,30)
    except Exception as exc:
        # Do not emit paths, connection strings or key material.
        if isinstance(exc, RuntimeError) and str(exc).startswith(("PORT ", "TWIGGY_", "GENIE_", "Live mode", "Twiggy requires")):
            print(str(exc),file=sys.stderr)
        else:
            print("Deployment preflight failed. Verify original dataset and local dependencies.",file=sys.stderr)
        return 1
    os.environ["TWIGGY_PUBLIC_ORIGIN"]=public
    print("DEPLOY_PREFLIGHT_OK (catalogue and state storage verified; live provider not probed)",flush=True)
    if args.check_only:
        return 0
    import uvicorn
    uvicorn.run("main:app",host=bind_host(),port=port,workers=1,access_log=False,
                proxy_headers=False)
    return 0


if __name__=="__main__":
    sys.exit(main())
