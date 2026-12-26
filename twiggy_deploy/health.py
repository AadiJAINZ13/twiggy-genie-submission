"""Container readiness probe. Only exits successfully for a ready local app."""
import json
import os
from urllib.request import build_opener, ProxyHandler
from urllib.error import URLError


def main():
    try:
        port=int(os.getenv("PORT","8010"))
        with build_opener(ProxyHandler({})).open(f"http://127.0.0.1:{port}/ready",timeout=3) as response:
            return 0 if response.status==200 and json.load(response)=={"status":"ready"} else 1
    except (URLError, OSError, ValueError):
        return 1


if __name__=="__main__":
    raise SystemExit(main())
