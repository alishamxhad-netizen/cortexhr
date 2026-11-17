"""CX-17 load test: what breaks first if 100 people call the API at once?

    python load_test.py https://cortexhr-api.onrender.com                 # 100 users x 3 requests
    python load_test.py URL --users 100 --per-user 3 --save reports/cx17_load_live.txt

1. One quiet pass: each endpoint called alone, to know its normal time.
2. The burst: N simulated users (threads) start at the same moment; each makes a few requests across the models
   (health, pay band, forecast, chat, signed-in chat, attrition, resumes, payroll anomaly), each chat user with
   their own conversation.
3. The report: per endpoint how many answered, how many failed and how (timeout, 5xx, connection refused), the
   median / 95th percentile / slowest time against the quiet time, and the server's memory before and after.

Standard library only. Point it only at your own service.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from smoke_test import load_checks

HR, EMP = "EMP-0011", "EMP-0188"


def requests_mix() -> list[dict]:
    """The calls a busy morning would make, taken from the smoke checks (so they are known to be valid)."""
    by_name = {c["name"]: c for c in load_checks()["checks"]}
    pick = ["health", "pay band: R002, 4 years", "forecast: company headcount", "chat: policy question",
            "chat: signed-in question", "attrition: one employee", "resumes: rank two", "anomaly: payroll"]
    return [{"name": n, "method": by_name[n]["method"], "path": by_name[n]["path"],
             "headers": by_name[n].get("headers", {}), "body": by_name[n].get("body")} for n in pick]


def call(base: str, req: dict, timeout: float, session: str | None = None) -> tuple[str, float]:
    """One request -> (outcome, milliseconds). Outcome: '200', '503', 'timeout', 'refused', 'reset'..."""
    body = req["body"]
    if session and isinstance(body, dict) and "session_id" in body:
        body = {**body, "session_id": session}                       # every user has their own conversation
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base + req["path"], data=data, method=req["method"],
                                     headers={"Content-Type": "application/json", "User-Agent": "cortexhr-load-test/1.0",
                                              **req["headers"]})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as r:
            r.read()
            outcome = str(r.status)
    except urllib.error.HTTPError as e:
        outcome = str(e.code)
    except (TimeoutError, urllib.error.URLError, ConnectionError, OSError) as e:
        reason = getattr(e, "reason", e)
        text = f"{type(reason).__name__} {reason}".lower()
        outcome = ("timeout" if "timed out" in text or "timeout" in text else
                   "refused" if "refused" in text else "reset" if "reset" in text or "aborted" in text else "error")
    return outcome, (time.perf_counter() - start) * 1000


def health(base: str) -> dict:
    try:
        with urllib.request.urlopen(base + "/v1/health", timeout=120) as r:
            return json.loads(r.read())
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return {}


def pct(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    values = sorted(values)
    return values[min(len(values) - 1, int(round(q * (len(values) - 1))))]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Burst-test your own CortexHR API.")
    parser.add_argument("url")
    parser.add_argument("--users", type=int, default=100)
    parser.add_argument("--per-user", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--save")
    args = parser.parse_args(argv)
    base, mix = args.url.rstrip("/"), requests_mix()

    before = health(base)                                            # also wakes a sleeping service
    if not before:
        print("The API did not answer /v1/health; nothing to test.")
        return 2
    quiet = {r["name"]: call(base, r, args.timeout, "quiet")[1] for r in mix}

    results: list[tuple[str, str, float]] = []
    lock, gate = threading.Lock(), threading.Barrier(args.users)

    def user(i: int):
        gate.wait()                                                  # everyone starts at the same moment
        for k in range(args.per_user):
            req = mix[(i + k) % len(mix)]
            outcome, ms = call(base, req, args.timeout, f"load-{i}")
            with lock:
                results.append((req["name"], outcome, ms))

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        list(pool.map(user, range(args.users)))
    seconds = time.perf_counter() - start
    after = health(base)

    by = defaultdict(list)
    for name, outcome, ms in results:
        by[name].append((outcome, ms))
    ok_all = [ms for _, o, ms in results if o.startswith("2")]
    outcomes = Counter(o for _, o, _ in results)
    lines = [f"CortexHR load test -> {base} | {args.users} users at once x {args.per_user} requests = {len(results)} requests | "
             f"{datetime.now().astimezone():%Y-%m-%d %H:%M (UTC%z)}",
             f"finished in {seconds:.1f} s ({len(results) / seconds:.1f} requests/s); outcomes: "
             + ", ".join(f"{o} x{n}" for o, n in outcomes.most_common()),
             f"{'endpoint':<30} {'ok':>4} {'failed':>6}  {'alone':>7}  {'median':>7}  {'p95':>7}  {'slowest':>8}"]
    for req in mix:
        rows = by[req["name"]]
        good = [ms for o, ms in rows if o.startswith("2") or o in ("403", "422")]
        failed = Counter(o for o, _ in rows if not (o.startswith("2") or o in ("403", "422")))
        lines.append(f"{req['name']:<30} {len(good):>4} {sum(failed.values()):>6}  {quiet[req['name']]:>6.0f}ms "
                     f"{statistics.median(good) if good else float('nan'):>7.0f}  {pct(good, .95):>7.0f}  "
                     f"{max(good) if good else float('nan'):>7.0f}ms" + (f"  {dict(failed)}" if failed else ""))
    mem = lambda h: h.get("process", {})
    lines.append(f"all answered requests: median {statistics.median(ok_all) if ok_all else float('nan'):.0f} ms, "
                 f"p95 {pct(ok_all, .95):.0f} ms, slowest {max(ok_all) if ok_all else float('nan'):.0f} ms")
    lines.append(f"server memory: {mem(before).get('memory_mb')} MB before, {mem(after).get('memory_mb')} MB after "
                 f"(peak {mem(after).get('peak_memory_mb')} MB); open chat sessions {after.get('chat', {}).get('open_sessions')}; "
                 f"still up after the burst: {'yes' if after.get('status') == 'ok' else 'NO'}"
                 + ("" if not after or after.get('started_at') == before.get('started_at') else " (it RESTARTED during the test)"))
    text = "\n".join(lines)
    print(text)
    if args.save:
        Path(args.save).write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
