"""CX-18 · Run the CortexHR monitor: drift of the attrition model's inputs and the fairness re-runs.

    python monitor.py                         print the report (exit code 0 = OK or WATCH, 1 = ALERT, 2 = failed)
    python monitor.py --live https://...      also compare with the live service's GET /v1/monitoring
    python monitor.py --json r.json --markdown r.md     save the report as JSON and as Markdown too
    python monitor.py --today 2027-04-01      as if run on that date (an acknowledgement expires after its review date)
    python monitor.py --make-secret FILE      print the GitHub secret for the scheduled gender check (from the vault
                                              file unlock_CX-15_protected_attributes.csv); never commit it

The gender pay check needs protected data, which is never in the repository: it runs when --protected FILE,
$CORTEXHR_PROTECTED_FILE or the git-ignored 04_Validation_Vault folder provides it, and says SKIPPED otherwise.
The scheduled job (.github/workflows/monitor.yml) runs this file every 6 hours.
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from datetime import date
from pathlib import Path


def live_result(url: str, local: dict) -> dict:
    """Wake the live service if it sleeps, read its GET /v1/monitoring and compare (smoke_test.py's helpers)."""
    from cortexhr import monitoring as mon
    from smoke_test import http_sender, wake

    send = http_sender(url)
    try:
        wake(send)
        status, text, _ = send("GET", "/v1/monitoring", {}, None, 60)
    except (OSError, TimeoutError) as e:
        return {"status": mon.WATCH, "message": f"{url} did not answer ({e}). The smoke test workflow can tell more."}
    if status != 200:
        return {"status": mon.WATCH, "message": f"{url}/v1/monitoring answered {status}: is CX-18 deployed?"}
    return mon.compare_with_live(local, json.loads(text))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CortexHR monitor: drift and fairness (CX-18)")
    parser.add_argument("--live", default="", help="the live API address to compare with (empty: skip)")
    parser.add_argument("--json", help="also save the report as JSON")
    parser.add_argument("--markdown", help="also append the report as Markdown (e.g. $GITHUB_STEP_SUMMARY)")
    parser.add_argument("--protected", help="the protected-attributes file for the gender check (never commit it)")
    parser.add_argument("--today", type=date.fromisoformat, help="run as if on this date (YYYY-MM-DD)")
    parser.add_argument("--make-secret", metavar="FILE", help="print the GitHub secret value for the gender check")
    args = parser.parse_args(argv)

    warnings.filterwarnings("ignore")                       # library notices are not part of the report
    from cortexhr import monitoring as mon

    if args.make_secret:
        print(mon.make_secret(args.make_secret))
        return 0
    try:
        found = mon.find_protected(args.protected)
        protected = mon.load_protected(found) if found else None
        report = mon.run(protected=protected, today=args.today, where="monitor.py" if not args.today else f"monitor.py, as if on {args.today}",
                         protected_note="no protected data here (see monitor.py --help)")
        if args.live.strip():
            mon.add_live(report, live_result(args.live.strip(), report))
    except Exception as e:                                  # the monitor itself failed: say so, exit 2
        print(f"MONITOR FAILED: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(mon.format_report(report))
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=1, default=str) + "\n", encoding="utf-8")
    if args.markdown:
        with open(args.markdown, "a", encoding="utf-8") as f:
            f.write(mon.format_markdown(report))
    return mon.exit_code(report["status"])


if __name__ == "__main__":
    sys.exit(main())
