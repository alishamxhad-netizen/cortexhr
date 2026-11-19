"""Run the console:   python -m console   (then open http://127.0.0.1:7860)

    $env:CORTEXHR_API_URL = "https://cortexhr-api-xq7p.onrender.com"   # PowerShell: use the live API
    python -m console

On Render the Dockerfile runs:  python -m console --host 0.0.0.0 --port $PORT
"""
import argparse
import logging
import os
import sys

import uvicorn

from . import CONSOLE_VERSION
from .api import ENV_VAR, api_url


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the CortexHR Insights Console.")
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to accept connections from other machines")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "7860")))
    args = parser.parse_args(argv)
    try:
        url = api_url()                                   # fail now, with a clear message, if the address is wrong
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)      # the console logs each API call itself, with its id
    source = ENV_VAR if os.environ.get(ENV_VAR) else "default; set " + ENV_VAR + " to change it"
    print(f"CortexHR Insights Console ({CONSOLE_VERSION}) on http://{args.host}:{args.port}  ->  API {url} ({source})", flush=True)
    uvicorn.run("console.app:app", host=args.host, port=args.port, log_level="info", access_log=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
