"""Do the live service's numbers match the repository's? (CX-20 release check)

    python live_check.py https://cortexhr-api-xq7p.onrender.com --save reports/cx20_live_check.txt

The same requests go to the live API and to this repository's API running inside this process: the same code, the
same saved models and data, and the live service's settings from render.yaml. 125 requests cover every model:
every anomaly example and February's whole payroll run, single chat turns (with and without a sign-in), all 430 risk
scores, every job's example resumes, a pay band for every role, every forecast and the monitor. Every answer must be
the same. Numbers are compared with a tolerance of one part in a million, because Windows and Linux can differ in
the last digit of a float; anything else must be equal. Times, dates of the run and session ids are left out.

It also checks the live answers against two committed reports: the 430 risk scores, bands and reasons against
reports/cx14_attrition_risk_2026.csv, and every forecast number against reports/cx16_forecast_2026-10_to_2027-03.csv.

Exit code: 0 = everything the same, 1 = something differs, 2 = the live API could not be reached.
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
import yaml

import smoke_test

ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "api_skeleton" / "examples"
CONSOLE_EXAMPLES = ROOT / "console" / "examples"
HR, EMPLOYEE = "EMP-0011", "EMP-0188"           # demo users: an HR manager and an employee
RELATIVE = 1e-6                                   # "the same number": Windows and Linux can differ in the last digit
VOLATILE = {"scored_at", "checked_at", "seconds", "session_id"}   # times of this run and the chat's session id
CHAT = [                                          # (who, message): single turns, each in a fresh session
    (None, "how many casual leaves do I get"),
    (None, "hello"),
    (EMPLOYEE, "how many casual leaves do I have left"),
    (EMPLOYEE, "show my payslip for september"),
    (EMPLOYEE, "what is my manager's salary"),
    (EMPLOYEE, "which employees are likely to leave"),
    (HR, "which departments have the highest attrition risk"),
    (HR, "what is the headcount forecast for next quarter"),
]


def live_settings(blueprint: Path = ROOT / "render.yaml") -> dict[str, str]:
    """The API service's environment variables in render.yaml, so the local API runs exactly as the live one."""
    services = yaml.safe_load(blueprint.read_text(encoding="utf-8"))["services"]
    api = next(s for s in services if s["name"] == "cortexhr-api")
    return {v["key"]: str(v["value"]) for v in api.get("envVars", []) if "value" in v}


def local_sender():
    """send(method, path, headers, body, timeout) -> (status, text, ms) for the repository's API in this process."""
    os.environ.update(live_settings())
    from fastapi.testclient import TestClient                     # imported here: after the settings are in place

    from api_skeleton.app.main import app
    client = TestClient(app)
    client.__enter__()                                            # runs the start-up: every model loaded once
    logging.getLogger("cortexhr.api").setLevel(logging.WARNING)   # no log line per request: the report is the output

    def send(method: str, path: str, headers: dict, body, timeout: float):
        start = time.perf_counter()
        response = client.request(method, path, headers=headers, json=body)
        return response.status_code, response.text, (time.perf_counter() - start) * 1000

    return send


def health_view(health: dict) -> dict:
    """The parts of /v1/health that must be the same: versions, what each model was trained on, the settings.
    Left out: the commit, Python's patch version, memory, start-up time, load times and open chat sessions."""
    keep = {
        "api_version": health["api_version"], "environment": health["environment"],
        "libraries": health["release"]["libraries"], "models": {
            kind: {k: m[k] for k in ("model_version", "trained_at", "trained_on", "same_library_versions")}
            for kind, m in health["models"].items()},
        "chat": {k: health["chat"][k] for k in ("model_version", "confidence_threshold", "trained_on",
                                                "same_library_versions", "rebuilt_on_load", "hr_service", "today")},
        "attrition": {k: health["attrition"][k] for k in ("model_version", "as_of", "rows", "rebuilt_on_load")},
        "monitoring": {k: health["monitoring"][k] for k in ("monitor_version", "status")},
    }
    return keep | {k: health[k] for k in ("resumes", "pay_band", "forecast", "settings", "limits")}


def differences(live, local, where: str = "") -> list[str]:
    """Every place where two JSON answers differ (numbers within RELATIVE count as the same)."""
    if isinstance(live, dict) and isinstance(local, dict):
        found = []
        for key in sorted(set(live) | set(local)):
            if key in VOLATILE:
                continue
            if key not in live or key not in local:
                found.append(f"{where}.{key}: only in {'the repository' if key in local else 'the live answer'}")
            else:
                found += differences(live[key], local[key], f"{where}.{key}")
        return found
    if isinstance(live, list) and isinstance(local, list):
        if len(live) != len(local):
            return [f"{where}: {len(live)} items live, {len(local)} in the repository"]
        return [d for i, (a, b) in enumerate(zip(live, local)) for d in differences(a, b, f"{where}[{i}]")]
    if isinstance(live, bool) or isinstance(local, bool):                 # in an answer, true is not the number 1
        return [] if live is local else [f"{where}: live {str(live)[:80]!r}, repository {str(local)[:80]!r}"]
    if isinstance(live, (int, float)) and isinstance(local, (int, float)):
        return [] if math.isclose(live, local, rel_tol=RELATIVE, abs_tol=1e-9) else [f"{where}: live {live}, repository {local}"]
    return [] if live == local else [f"{where}: live {str(live)[:80]!r}, repository {str(local)[:80]!r}"]


def probes(local) -> list[dict]:
    """The requests to compare, built from the examples in the repository and the repository's own lists."""
    def example(name: str):
        return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))

    def get(path: str, headers: dict | None = None):
        status, text, _ = local("GET", path, headers or {}, None, 60)
        return json.loads(text)

    hr = {"X-Demo-User": HR}
    found = [{"area": "health", "name": "versions and settings", "method": "GET", "path": "/v1/health"}]
    for name in ["attendance_normal.json", "attendance_impossible_hours.json"]:
        found.append({"area": "anomaly", "name": name, "method": "POST", "path": "/v1/anomaly/attendance", "body": example(name)})
    for name in ["payroll_normal.json", "payroll_decimal_slip.json", "payroll_second_payment.json"]:
        found.append({"area": "anomaly", "name": name, "method": "POST", "path": "/v1/anomaly/payroll", "body": example(name)})
    found.append({"area": "anomaly", "name": "February 2026 payroll run (418 payslips)", "method": "POST",
                  "path": "/v1/anomaly/payroll/batch", "body": example("payroll_run_2026_02.json")})
    for who, message in CHAT:
        found.append({"area": "chat", "name": f"{who or 'not signed in'}: {message}", "method": "POST", "path": "/v1/chat",
                      "headers": {"X-Demo-User": who} if who else {}, "body": {"message": message, "session_id": "check"}})
    found.append({"area": "attrition", "name": "one employee (EMP-0599)", "method": "GET",
                  "path": "/v1/attrition/risk/EMP-0599", "headers": hr})
    covered = set()
    lists = [f"band={band}" for band in ("High", "Medium")] + [f"band=Low&department_id={d}" for d in
                                                                 sorted({r["department_id"] for r in get("/v1/pay/roles")})]
    for query in lists:
        path = f"/v1/attrition/risk?{query}&limit=100"
        covered |= {r["employee_id"] for r in get(path, hr)["rows"]}
        found.append({"area": "attrition", "name": query, "method": "GET", "path": path, "headers": hr})
    everyone = pd.read_csv(ROOT / "reports" / "cx14_attrition_risk_2026.csv")["employee_id"]
    for employee in sorted(set(everyone) - covered):             # rows a list of 100 cannot reach (a big department)
        found.append({"area": "attrition", "name": employee, "method": "GET", "path": f"/v1/attrition/risk/{employee}",
                      "headers": hr})
    found.append({"area": "resumes", "name": "the 10 jobs", "method": "GET", "path": "/v1/resumes/jobs"})
    for job_id, resumes in json.loads((CONSOLE_EXAMPLES / "resumes.json").read_text(encoding="utf-8")).items():
        found.append({"area": "resumes", "name": f"{job_id}: {len(resumes)} example resumes", "method": "POST",
                      "path": "/v1/resumes/rank", "headers": hr, "body": {"job_id": job_id, "resumes": resumes}})
    found.append({"area": "pay band", "name": "the roles", "method": "GET", "path": "/v1/pay/roles"})
    for role in get("/v1/pay/roles"):
        found.append({"area": "pay band", "name": f"{role['role_id']}, 3 years", "method": "POST", "path": "/v1/pay/band",
                      "body": {"role_id": role["role_id"], "prior_experience_years": 3}})
    for metric in ["headcount_end", "exits", "hires", "attrition_rate_monthly_pct"]:
        found.append({"area": "forecast", "name": f"ALL {metric}", "method": "GET",
                      "path": f"/v1/forecast?department_id=ALL&metric={metric}"})
    for d in sorted({r["department_id"] for r in get("/v1/pay/roles")}):
        found.append({"area": "forecast", "name": f"{d} headcount_end", "method": "GET",
                      "path": f"/v1/forecast?department_id={d}&metric=headcount_end"})
    found.append({"area": "monitoring", "name": "latest status", "method": "GET", "path": "/v1/monitoring"})
    return found


def compare(probe: dict, live_send, local_send) -> dict:
    """Send one probe to both APIs (the chat in a fresh session each) and list the differences."""
    answers = []
    for send in (live_send, local_send):
        body = probe.get("body")
        if probe["path"] == "/v1/chat":
            body = body | {"session_id": f"check-{uuid.uuid4().hex[:12]}"}
        try:
            status, text, ms = send(probe["method"], probe["path"], probe.get("headers", {}), body, smoke_test.TIMEOUT)
        except OSError as err:                                    # no answer in time, connection reset, ...
            return probe | {"status": 0, "ms": 0.0, "problems": [f"no answer ({type(err).__name__})"], "live": None}
        answers.append((status, json.loads(text) if text.startswith(("{", "[")) else text, ms))
    (live_status, live, ms), (local_status, local, _) = answers
    if probe["area"] == "health":
        live, local = health_view(live), health_view(local)
    problems = [] if live_status == local_status else [f"status: live {live_status}, repository {local_status}"]
    return probe | {"status": live_status, "ms": ms, "problems": problems + differences(live, local), "live": live}


def against_reports(results: list[dict]) -> list[str]:
    """The live risk list and forecast against the committed CX-14 and CX-16 reports."""
    lines = []
    risk = pd.read_csv(ROOT / "reports" / "cx14_attrition_risk_2026.csv").set_index("employee_id")
    seen = {}
    for r in results:
        if r["area"] == "attrition" and isinstance(r["live"], dict):
            for row in r["live"].get("rows", [r["live"]]):
                if "employee_id" in row:
                    seen[row["employee_id"]] = row
    wrong = [e for e, row in seen.items() if e not in risk.index or abs(row["risk_score_12m"] - risk.at[e, "risk_score_12m"]) > 5e-4
             or any(row[c] != risk.at[e, c] for c in ["risk_band", "top_reason_1", "top_reason_2", "top_reason_3"])]
    lines.append(f"  {'SAME' if len(seen) == len(risk) and not wrong else 'DIFF'}  risk list: {len(seen)} of {len(risk)} "
                 f"employees live; score (to 3 decimals), band and 3 reasons equal for {len(seen) - len(wrong)} "
                 f"(reports/cx14_attrition_risk_2026.csv)")
    lines += [f"        - {e}" for e in wrong[:10]]
    forecast = pd.read_csv(ROOT / "reports" / "cx16_forecast_2026-10_to_2027-03.csv")
    want = {(r.department_id, r.metric, r.forecast_month): r for r in forecast.itertuples()}
    checked, off = 0, []
    for r in results:
        if r["area"] == "forecast" and isinstance(r["live"], dict):
            for row in r["live"].get("rows", []):
                key = (row["department_id"], row["metric"], row["forecast_month"])
                checked += 1
                ref = want.get(key)
                if ref is None or any(abs(row[c] - getattr(ref, c)) > 0.051 for c in ("forecast_value", "lower_80", "upper_80")):
                    off.append(key)
    lines.append(f"  {'SAME' if checked and not off else 'DIFF'}  forecast: {checked - len(off)} of {checked} live rows equal "
                 f"the report's value and 80% range (reports/cx16_forecast_2026-10_to_2027-03.csv)")
    lines += [f"        - {k}" for k in off[:10]]
    return lines


def report(results: list[dict], url: str, health: dict, woke: float, seconds: float, extra: list[str]) -> str:
    lines = [f"CortexHR live check -> {url}", "Same requests to the live API and to this repository's API "
             "(same code, models and data; settings from render.yaml)."]
    if woke > 5:
        lines.append(f"  (the service was asleep: it took {woke:.0f} s to wake up)")
    for area in dict.fromkeys(r["area"] for r in results):
        mine = [r for r in results if r["area"] == area]
        same = sum(not r["problems"] for r in mine)
        lines.append(f"  {'SAME' if same == len(mine) else 'DIFF'}  {area:<11} {same:>3} of {len(mine):>3} answers the same")
        for r in mine:
            if r["problems"]:
                lines.append(f"        - {r['name']}: " + "; ".join(r["problems"][:3]))
    lines += extra
    total, same = len(results), sum(not r["problems"] for r in results)
    release = health.get("release", {})
    lines.append(f"{same} of {total} answers the same in {seconds:.0f} s | live API {health.get('api_version')}, commit "
                 f"{release.get('commit')}, Python {release.get('python')} | this computer: Python {sys.version.split()[0]} "
                 f"| {datetime.now().astimezone():%Y-%m-%d %H:%M (UTC%z)}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare the live CortexHR API with this repository.")
    parser.add_argument("url", nargs="?", default=os.environ.get("CORTEXHR_API_URL", "https://cortexhr-api-xq7p.onrender.com"))
    parser.add_argument("--save", help="also write the result to this file (evidence for the report)")
    args = parser.parse_args(argv)
    live = smoke_test.http_sender(args.url)
    print(f"Waking {args.url} ...", flush=True)
    try:
        woke, health = smoke_test.wake(live)
    except TimeoutError as e:
        print(f"FAIL: {e}")
        return 2
    print("Starting this repository's API in this process (about 20 s) ...", flush=True)
    local = local_sender()
    todo = probes(local)
    print(f"Comparing {len(todo)} answers ...", flush=True)
    start = time.perf_counter()
    results = [compare(p, live, local) for p in todo]
    text = report(results, args.url, health, woke, time.perf_counter() - start, against_reports(results))
    print(text)
    if args.save:
        Path(args.save).write_text(text + "\n", encoding="utf-8")
    ok = all(not r["problems"] for r in results) and "DIFF" not in text
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
