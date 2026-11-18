"""CX-17 smoke test: is the CortexHR API up, and does every model give a real answer?

    python smoke_test.py https://cortexhr-api.onrender.com
    python smoke_test.py                      # CORTEXHR_API_URL, else http://127.0.0.1:8000
    python smoke_test.py URL --save reports/cx17_smoke_live.txt

It runs the 13 checks in api_skeleton/app/static/smoke_checks.json: /v1/health, one real prediction from each
model (anomaly x2, chat x2, attrition, resumes, pay band, forecast), the monitor's latest status (CX-18), the try-it
page, and two safety checks (an employee cannot read someone's risk; a pay band refuses gender). The try-it page runs the SAME file in a
phone's browser, so "run the smoke test from your phone" is one tap.

Standard library only (no pip install), so it also runs in GitHub Actions and in phone Python apps.
Exit code: 0 = every check passed, 1 = a check failed, 2 = the API could not be reached.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

CHECKS_FILE = Path(__file__).resolve().parent / "api_skeleton" / "app" / "static" / "smoke_checks.json"
WAKE_SECONDS = 240          # Render's free plan sleeps after 15 idle minutes; waking takes about a minute or two
TIMEOUT = 60

TESTS = {
    "eq": lambda got, want: got == want,
    "ne": lambda got, want: got != want,
    "in": lambda got, want: got in want,
    "gt": lambda got, want: got > want,
    "ge": lambda got, want: got >= want,
    "lt": lambda got, want: got < want,
    "le": lambda got, want: got <= want,
    "len": lambda got, want: len(got) == want,
    "contains": lambda got, want: want in got,
    "startswith": lambda got, want: str(got).startswith(want),
}


def load_checks(path: Path = CHECKS_FILE) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def pick(data, field: str):
    """'rows.5.forecast_value' -> data['rows'][5]['forecast_value']."""
    for part in field.split("."):
        data = data[int(part)] if isinstance(data, list) else data[part]
    return data


def _short(value) -> str:
    text = json.dumps(value) if not isinstance(value, str) else value
    return text if len(text) <= 60 else text[:57] + "..."


def evaluate(check: dict, status: int, text: str) -> list[str]:
    """What is wrong with one reply (empty list = the check passed)."""
    problems = [] if status == check["status"] else [f"status {status}, expected {check['status']}"]
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    for field, test, want in check["expect"]:
        try:
            got = text if field == "$text" else pick(data, field)
            ok = TESTS[test](got, want)
        except (KeyError, IndexError, TypeError, ValueError):
            problems.append(f"{field} missing")
            continue
        if not ok:
            problems.append(f"{field} = {_short(got)}, expected {test} {_short(want)}")
    return problems


def http_sender(base_url: str):
    """send(method, path, headers, body, timeout) -> (status, text, milliseconds), over the internet."""
    base = base_url.rstrip("/")

    def send(method: str, path: str, headers: dict, body, timeout: float):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(base + path, data=data, method=method, headers={
            "Content-Type": "application/json", "User-Agent": "cortexhr-smoke-test/1.0", **headers})
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=timeout) as r:
                status, text = r.status, r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:                     # 4xx / 5xx still carry a body we want to check
            status, text = e.code, e.read().decode("utf-8", errors="replace")
        return status, text, (time.perf_counter() - start) * 1000

    return send


def wake(send, wait: float = WAKE_SECONDS) -> tuple[float, dict]:
    """Call /v1/health until it answers 200. A sleeping free instance can take a minute or two to start."""
    start, said = time.monotonic(), False
    while True:
        try:
            status, text, _ = send("GET", "/v1/health", {}, None, min(TIMEOUT, wait))
            if status == 200:
                return time.monotonic() - start, json.loads(text)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            pass
        if time.monotonic() - start > wait:
            raise TimeoutError(f"no answer from /v1/health after {wait:.0f} s")
        if not said:
            print("  waking the service up (the free plan sleeps after 15 idle minutes)...", flush=True)
            said = True
        time.sleep(5)


def run(send, checks: dict) -> list[dict]:
    results = []
    for check in checks["checks"]:
        try:
            status, text, ms = send(check["method"], check["path"], check.get("headers", {}), check.get("body"), TIMEOUT)
            problems = evaluate(check, status, text)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            status, ms, problems = 0, 0.0, [f"no answer ({type(e).__name__})"]
        results.append({"name": check["name"], "model": check["model"], "status": status, "ms": ms,
                        "ok": not problems, "problems": problems})
    return results


def report(results: list[dict], target: str, seconds: float, health: dict, woke: float) -> str:
    lines = [f"CortexHR smoke test -> {target}"]
    if woke > 5:
        lines.append(f"  (the service was asleep: it took {woke:.0f} s to wake up)")
    for r in results:
        lines.append(f"  {'PASS' if r['ok'] else 'FAIL'}  {r['name']:<28} {r['model']:<24} {r['status']:>3}  {r['ms']:>6.0f} ms")
        lines += [f"        - {p}" for p in r["problems"]]
    passed = sum(r["ok"] for r in results)
    release = health.get("release", {})
    process = health.get("process", {})
    lines.append(f"{passed} of {len(results)} checks passed in {seconds:.1f} s | API {health.get('api_version')} "
                 f"({health.get('environment')}), commit {release.get('commit')}, memory {process.get('memory_mb')} MB | "
                 f"{datetime.now().astimezone():%Y-%m-%d %H:%M (UTC%z)}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke-test a CortexHR API (local or live).")
    parser.add_argument("url", nargs="?", default=os.environ.get("CORTEXHR_API_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--save", help="also write the result to this file (evidence for the report)")
    args = parser.parse_args(argv)
    send = http_sender(args.url)
    print(f"Checking {args.url} ...", flush=True)
    try:
        woke, health = wake(send)
    except TimeoutError as e:
        print(f"FAIL: {e}. Is the address right? On Render, open the service's Logs.")
        return 2
    start = time.perf_counter()
    results = run(send, load_checks())
    text = report(results, args.url, time.perf_counter() - start, health, woke)
    print(text)
    if args.save:
        Path(args.save).write_text(text + "\n", encoding="utf-8")
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
