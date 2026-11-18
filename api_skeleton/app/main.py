"""CortexHR API (CX-17): every model behind one versioned API, loaded once at start-up.

  GET  /                               a small page to try a pay band (and run the smoke test from a phone)
  GET  /v1/health                      status, versions, memory, every model and how many times it was loaded
  POST /v1/anomaly/attendance          one employee-month -> one row in the official format          (CX-08)
  POST /v1/anomaly/payroll             one payslip         -> one row in the official format          (CX-08)
  POST /v1/anomaly/{kind}/batch        up to 1,000 rows    -> flags ranked by money at risk           (CX-08)
  POST /v1/chat                        one chat turn; X-Demo-User = the signed-in employee            (CX-09/10)
  GET  /v1/attrition/risk              the 2026 risk list, filtered, highest first     HR/ADMIN       (CX-13/14)
  GET  /v1/attrition/risk/{id}         one employee's score, band and 3 reasons        HR/ADMIN       (CX-14)
  GET  /v1/resumes/jobs                the 10 job ads the screener scores against                     (CX-11)
  POST /v1/resumes/rank                score and rank 1-50 resumes for one job          HR/ADMIN       (CX-11/12)
  GET  /v1/pay/roles                   the roles with a 2026 band                                     (CX-15)
  POST /v1/pay/band                    low / mid / high for a role and prior experience               (CX-15)
  GET  /v1/forecast                    6-month forecast with 80% ranges                               (CX-16)
  GET  /v1/monitoring                  drift of the attrition inputs + fairness re-runs (latest run)  (CX-18)

Models are read ONCE, in the lifespan below, never per request. Settings come from environment variables
(settings.py). Run from the repo folder:  python -m uvicorn api_skeleton.app.main:app --port 8000   then open /
"""
from __future__ import annotations

import logging
import os
import platform
import re
import sys
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from importlib.metadata import PackageNotFoundError, version as package_version
from pathlib import Path

import anyio
import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # the repo folder, so `cortexhr` imports

from cortexhr import __version__, chat, dialogue, explain, hr_services, monitoring, pay, resumes, scoring  # noqa: E402
from cortexhr import forecast as fc  # noqa: E402
from cortexhr.paths import load_sheet  # noqa: E402

from .schemas import (FORECAST_METRICS, MAX_BATCH_ROWS, AnomalyOut, AttendanceBatchIn, AttendanceIn,  # noqa: E402
                      BatchOut, ChatIn, ChatOut, ForecastOut, JobOut, MonitoringOut, PayBandIn, PayBandOut,
                      PayrollBatchIn, PayrollIn, ResumeRankIn, ResumeRankOut, RiskListOut, RiskOut, RoleOut)
from .settings import load_settings  # noqa: E402

API_VERSION = __version__          # one version for the package and the API (0.17.0 = CX-17)
MAX_BODY_BYTES = 2_000_000          # 2 MB: a full 1,000-row batch is about 0.6 MB
STATIC_DIR = Path(__file__).parent / "static"
LIBRARIES = ["fastapi", "pydantic", "pandas", "numpy", "scikit-learn", "lightgbm", "shap"]
SCHEDULE = ("GitHub Actions 'Monitor (drift and fairness)' runs monitor.py every 6 hours with the gender data too, and "
            "compares its result with this one (.github/workflows/monitor.yml)")
log = logging.getLogger("cortexhr.api")
SETTINGS = load_settings()          # read once at import: CORS needs it before the app starts


def _setup_logging(level: str) -> None:
    """One line per request on stdout, which is what the host's log viewer shows (Render: Logs)."""
    if not log.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
        log.addHandler(handler)
        log.propagate = False
    log.setLevel(level.upper())


def _memory_mb() -> dict:
    """Current and peak memory of this process (Linux, where it is deployed; None elsewhere)."""
    try:
        status = Path("/proc/self/status").read_text()
        kb = {k: int(re.search(rf"{k}:\s+(\d+)", status).group(1)) for k in ("VmRSS", "VmHWM")}
        return {"memory_mb": kb["VmRSS"] // 1024, "peak_memory_mb": kb["VmHWM"] // 1024}
    except (OSError, AttributeError):
        return {"memory_mb": None, "peak_memory_mb": None}


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = load_settings()
    _setup_logging(settings.log_level)
    # how many requests are computed at once; the others wait (cheaply) for a free thread. On a tenth of a CPU, 40
    # threads only fight over it and starve the health check; 4 finish the same work with far less waiting.
    anyio.to_thread.current_default_thread_limiter().total_tokens = settings.threads
    started = time.perf_counter()
    app.state.settings = settings
    app.state.requests_served = 0
    app.state.counter_lock = threading.Lock()
    loads = app.state.load_counts = {}

    def loaded(name: str, value):
        loads[name] = loads.get(name, 0) + 1
        log.info("loaded %s", name)
        return value

    # every model, read from models/ ONCE
    app.state.bundles = loaded("anomaly", scoring.load_bundles())                       # CX-08
    app.state.chatbot = loaded("chat", chat.load_chatbot())                          # CX-09
    app.state.risk = loaded("attrition", explain.batch_report())                       # CX-13/14
    jobs = load_sheet("job_descriptions")
    app.state.ranker = loaded("resumes",
                              resumes.ResumeRanker(jobs).fit(load_sheet("resumes")["resume_text"]))   # CX-11/12
    app.state.pay = loaded("pay_band", pay.load_recommender())                              # CX-15
    app.state.forecast = loaded("forecast", fc.load_forecast())                         # CX-16
    ai = hr_services.AIServices(app.state.bundles, risk=app.state.risk, pay=app.state.pay, forecast=app.state.forecast)
    app.state.dialogue = dialogue.DialogueManager(app.state.chatbot, hr=hr_services.client_from_env(), ai=ai,
                                                  store=dialogue.SessionStore(max_sessions=settings.max_sessions),
                                                  today=settings.today_date())
    app.state.jobs = jobs.set_index("job_id")
    # CX-18: the monitor runs once here, on the data and models this service uses (so again after every deploy or
    # restart). It reuses the loaded screener and pay model. No protected data is ever in the service: gender is checked
    # by the scheduled job only.
    app.state.monitoring = monitoring.run(ranker=app.state.ranker, recommender=app.state.pay,
                                          where="live service: run at start-up on the data and models it serves",
                                          protected_note="the live service holds no protected data; the scheduled job checks gender")
    log.info("monitor: %s", app.state.monitoring["status"])
    app.state.started_at = datetime.now().isoformat(timespec="seconds")
    app.state.startup_seconds = round(time.perf_counter() - started, 1)
    log.info("CortexHR API %s ready in %.1fs (%s), memory %s MB", API_VERSION, app.state.startup_seconds,
             settings.env, _memory_mb()["memory_mb"])
    yield
    app.state.dialogue.hr.http.close()
    for name in ["bundles", "chatbot", "dialogue", "risk", "ranker", "pay", "forecast", "monitoring"]:
        setattr(app.state, name, None)


app = FastAPI(title="CortexHR API", version=API_VERSION, lifespan=lifespan,
              description="Fictional training project for Zenith Nova Technologies. Every output is a support "
                          "signal for human review, never a decision. Try it at / (no API knowledge needed).")
app.add_middleware(CORSMiddleware, allow_origins=list(SETTINGS.cors_origins), allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type", "X-Demo-User", "X-Request-ID"],
                   expose_headers=["X-Request-ID", "X-API-Version"])
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ------------------------------------------------------------------ clear 422 messages
@app.exception_handler(RequestValidationError)
async def explain_bad_input(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Turn Pydantic's error list into a message a person can act on."""
    problems = []
    for err in exc.errors():
        where = [str(p) for p in err["loc"] if p != "body"]
        problems.append({"field": ".".join(where) or "(whole request)",
                         "problem": err["msg"].removeprefix("Value error, "),
                         "you_sent": _short(err)})
    n = len(problems)
    return JSONResponse(status_code=422, content={
        "error": "invalid_input",
        "message": f"The request has {n} problem{'s' if n != 1 else ''}. Fix {'them' if n != 1 else 'it'} and send it again.",
        "problems": problems,
    })


def _short(err: dict):
    """What the caller sent, kept short: never echo a whole row or a 1,000-row list back."""
    if err["type"] == "missing":
        return "(missing)"
    sent = err.get("input")
    if isinstance(sent, dict):
        return "(the whole row)"
    if isinstance(sent, list):
        return f"(a list of {len(sent)} items)"
    if isinstance(sent, str) and len(sent) > 60:
        return sent[:60] + "..."
    return sent


# ------------------------------------------------------------------ every request: id, size limit, timing, one log line
SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


@app.middleware("http")
async def every_request(request: Request, call_next):
    """Give each request an id (or keep the caller's X-Request-ID), refuse oversized bodies before reading them,
    turn an unexpected crash into a JSON 500 that quotes the id, and log one line. The same id is in the log and in
    the response header, so "it failed" can be traced to the exact log line."""
    sent = request.headers.get("x-request-id", "")
    rid = sent if SAFE_ID.match(sent) else uuid.uuid4().hex[:12]
    request.state.request_id = rid
    start = time.perf_counter()
    size = request.headers.get("content-length")
    if size and size.isdigit() and int(size) > MAX_BODY_BYTES:
        response = JSONResponse(status_code=413, content={
            "error": "request_too_large",
            "message": f"Requests are limited to {MAX_BODY_BYTES // 1_000_000} MB. Split the batch into smaller calls."})
    else:
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled error rid=%s %s %s", rid, request.method, request.url.path)
            response = JSONResponse(status_code=500, content={
                "error": "internal_error", "request_id": rid,
                "message": "Something went wrong on our side. The error is in the log; quote request_id if you report it."})
    ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = rid
    response.headers["X-API-Version"] = API_VERSION
    state = request.app.state
    if hasattr(state, "counter_lock"):
        with state.counter_lock:
            state.requests_served += 1
    level = logging.DEBUG if request.url.path == "/v1/health" else logging.INFO   # the host polls health constantly
    log.log(level, "%s %s %s %.0fms rid=%s", request.method, request.url.path, response.status_code, ms, rid)
    return response


# ------------------------------------------------------------------ sign-in (demo): the role comes from the login only
def _signed_in(x_demo_user: str | None, allowed: tuple[str, ...]) -> str:
    users = app.state.dialogue.users
    if x_demo_user is None or x_demo_user not in users:
        raise HTTPException(401, {"error": "not_signed_in",
                                  "message": "Send X-Demo-User with an HR or ADMIN employee id from demo_users.csv."})
    if users[x_demo_user] not in allowed:
        raise HTTPException(403, {"error": "not_allowed", "message": "This is for HR and Admin only."})
    return x_demo_user


def hr_or_admin(x_demo_user: str | None = Header(None, description="The signed-in employee id: HR or ADMIN only "
                                                                   "(demo sign-in; see demo_users.csv)")) -> str:
    return _signed_in(x_demo_user, ("HR", "ADMIN"))


# ------------------------------------------------------------------ helpers
def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _frame(rows: list[BaseModel]) -> pd.DataFrame:
    """Validated request rows -> the same columns the detectors read from the CSV sheets."""
    df = pd.DataFrame([r.model_dump() for r in rows])
    df["month"] = df["month"].map(lambda d: d.isoformat())
    return df


def _score(kind: str, rows: list[BaseModel]) -> pd.DataFrame:
    bundle = app.state.bundles[kind]
    df = _frame(rows)
    return scoring.score_attendance(df, bundle) if kind == "attendance" else scoring.score_payroll(df, bundle)


def _batch(kind: str, rows: list[BaseModel], include_unflagged: bool) -> BatchOut:
    explained = _score(kind, rows)
    scored_at = _now()
    shown = explained if include_unflagged else explained[explained["flagged"]]
    return BatchOut(
        model_version=app.state.bundles[kind]["model_version"], scored_at=scored_at,
        rows_scored=len(explained), rows_flagged=int(explained["flagged"].sum()),
        money_at_risk_total=round(float(explained["money_at_risk"].fillna(0).sum()), 2),
        results=scoring.to_official(shown, scored_at) if len(shown) else [],
    )


def _version(name: str) -> str | None:
    try:
        return package_version(name)
    except PackageNotFoundError:
        return None


def _plain(value):
    """NaN (pandas' 'no value') -> None, so the JSON says null instead of failing to encode."""
    return None if isinstance(value, float) and value != value else value


def _departments() -> dict:
    return app.state.dialogue.slots.departments              # D01 -> "Engineering", the names the chat uses


# ------------------------------------------------------------------ the try-it page
@app.get("/", include_in_schema=False)
async def try_it_page():
    """A page for people, not programmers: pick a role, get a pay band; run the smoke test from this device."""
    return FileResponse(STATIC_DIR / "index.html")


# ------------------------------------------------------------------ health
@app.get("/v1/health", tags=["health"])
async def health():
    """Is it up, which version and commit is live, how much memory it uses, and which models are loaded (once).
    `async` on purpose (CX-17 load test): ordinary endpoints wait for a worker thread (40 by default), so in a burst of
    100 callers the host's health check (5 s limit on Render) queued for 16 s and would have failed. Async, it runs on the
    event loop without waiting for a thread; it only reads values already in memory, so it never blocks the loop."""
    s, risk, rec, f = app.state.settings, app.state.risk, app.state.pay, app.state.forecast
    bundles = app.state.bundles
    return {
        "status": "ok", "service": "cortexhr-api", "api_version": API_VERSION, "environment": s.env,
        "release": {"commit": os.environ.get("RENDER_GIT_COMMIT", "local")[:7], "python": platform.python_version(),
                    "libraries": {name: _version(name) for name in LIBRARIES}},
        "started_at": app.state.started_at, "startup_seconds": app.state.startup_seconds,
        "process": {**_memory_mb(), "requests_served": app.state.requests_served, "cpu_count": os.cpu_count()},
        "load_counts": app.state.load_counts, "models_loaded_times": scoring.LOAD_COUNT,
        "models": {kind: {"model_version": b["model_version"], "trained_at": b["trained_at"],
                          "trained_on": b["trained_on"], "loaded_at": b["loaded_at"],
                          "same_library_versions": b["same_library_versions"]} for kind, b in bundles.items()},
        "chat": {"model_version": app.state.chatbot.version, "loaded_times": chat.LOAD_COUNT,
                 "confidence_threshold": app.state.chatbot.threshold,
                 "trained_on": app.state.chatbot.bundle["trained_on"], "loaded_at": app.state.chatbot.bundle["loaded_at"],
                 "same_library_versions": app.state.chatbot.bundle["same_library_versions"],
                 "rebuilt_on_load": app.state.chatbot.bundle["rebuilt_on_load"],
                 "hr_service": app.state.dialogue.hr.base_url, "open_sessions": len(app.state.dialogue.store.sessions),
                 "today": app.state.dialogue.today().isoformat()},
        "attrition": {k: risk[k] for k in ["model_version", "as_of", "rows", "loaded_at", "rebuilt_on_load"]},
        "resumes": {"model_version": resumes.MODEL_VERSION, "jobs": len(app.state.jobs)},
        "pay_band": {"model_version": rec.to_dict()["model_version"], "roles": len(rec.roles_)},
        "forecast": {"model_version": f["model_version"], "trained_through": f["trained_through"], "rows": len(f["rows"])},
        "monitoring": {k: app.state.monitoring[k] for k in ("monitor_version", "status", "checked_at")},
        "settings": s.public(),
        "limits": {"batch_rows": MAX_BATCH_ROWS, "request_bytes": MAX_BODY_BYTES, "resumes_per_call": 50},
    }


# ------------------------------------------------------------------ anomaly (CX-08)
@app.post("/v1/anomaly/attendance", response_model=AnomalyOut, tags=["anomaly"])
def anomaly_attendance(row: AttendanceIn):
    """Score one employee-month. Returns one row in the official sample_anomaly_results format."""
    return scoring.to_official(_score("attendance", [row]), _now())[0]


@app.post("/v1/anomaly/payroll", response_model=AnomalyOut, tags=["anomaly"])
def anomaly_payroll(row: PayrollIn):
    """Score one payslip. Returns one row in the official format, with money at risk if it is flagged."""
    return scoring.to_official(_score("payroll", [row]), _now())[0]


@app.post("/v1/anomaly/attendance/batch", response_model=BatchOut, tags=["anomaly"])
def anomaly_attendance_batch(batch: AttendanceBatchIn, include_unflagged: bool = False):
    """Score up to 1,000 employee-months in one call; flags come back ranked."""
    return _batch("attendance", batch.rows, include_unflagged)


@app.post("/v1/anomaly/payroll/batch", response_model=BatchOut, tags=["anomaly"])
def anomaly_payroll_batch(batch: PayrollBatchIn, include_unflagged: bool = False):
    """Score up to 1,000 payslips (a whole monthly run) in one call. Flags come back ranked by money at
    risk, and a second payslip for the same person and month inside the batch is caught too."""
    return _batch("payroll", batch.rows, include_unflagged)


# ------------------------------------------------------------------ chat (CX-09/10)
@app.post("/v1/chat", response_model=ChatOut, tags=["chat"])
def chat_message(msg: ChatIn, x_demo_user: str | None = Header(None, description="The signed-in employee id, "
                                                                                  "e.g. EMP-0188 (see demo_users.csv)")):
    """One turn of a conversation. Keep the same session_id for follow-ups ("and sick leave?").
    Without X-Demo-User you are not signed in: policies and small talk only."""
    try:
        return app.state.dialogue.handle(msg.message, msg.session_id, x_demo_user, msg.user_role)
    except dialogue.UnknownUser:
        raise HTTPException(401, {"error": "unknown_user",
                                  "message": "X-Demo-User must be an employee id from mock_services/mock_data/demo_users.csv."})


# ------------------------------------------------------------------ attrition risk (CX-13/14)
@app.get("/v1/attrition/risk", response_model=RiskListOut, tags=["attrition"])
def attrition_risk_list(band: str | None = Query(None, pattern="^(High|Medium|Low)$"),
                        department_id: str | None = Query(None, pattern=r"^D\d{2}$"),
                        limit: int = Query(20, ge=1, le=100), user: str = Depends(hr_or_admin)):
    """The 2026 batch, highest score first, filtered by band and department. HR and Admin only."""
    report = app.state.risk["report"]
    rows = report if band is None else report[report["risk_band"] == band]
    rows = rows if department_id is None else rows[rows["department_id"] == department_id]
    rows = rows.sort_values("risk_score_12m", ascending=False, kind="stable")
    return {"model_version": app.state.risk["model_version"], "as_of": app.state.risk["as_of"],
            "matching": len(rows), "returned": min(limit, len(rows)), "rows": rows.head(limit).to_dict("records")}


@app.get("/v1/attrition/risk/{employee_id}", response_model=RiskOut, tags=["attrition"])
def attrition_risk(employee_id: str, user: str = Depends(hr_or_admin)):
    """One employee's attrition risk from the 2026 batch: score, band (High = top 10%, Medium = next 20%) and the
    3 drivers that raised the score, in plain English. HR and Admin only, because an individual risk score is
    sensitive. Every answer needs human review."""
    report = app.state.risk["report"]
    if employee_id not in report.index:
        raise HTTPException(404, {"error": "not_found", "message": f"{employee_id} is not in the {app.state.risk['as_of']} "
                                                                     f"batch of {app.state.risk['rows']} active employees."})
    return report.loc[employee_id].to_dict()


# ------------------------------------------------------------------ resume screener (CX-11/12)
@app.get("/v1/resumes/jobs", response_model=list[JobOut], tags=["resumes"])
def resume_jobs():
    """The 10 job ads the screener scores against, with their must-have and nice-to-have skills."""
    return [{"job_id": jid, "job_title": j["job_title"], "department_id": j["department_id"], "job_level": int(j["job_level"]),
             "min_experience_years": int(j["min_experience_years"]),
             "required_skills": resumes.split_skills(j["required_skills"]),
             "nice_to_have_skills": resumes.split_skills(j["nice_to_have_skills"])}
            for jid, j in app.state.jobs.iterrows()]


@app.post("/v1/resumes/rank", response_model=ResumeRankOut, tags=["resumes"])
def resume_rank(body: ResumeRankIn, user: str = Depends(hr_or_admin)):
    """Score 1 to 50 resumes for one job and rank them, best first, with the evidence behind each score.
    HR and Admin only. Personal details are masked before scoring; years are shown, never scored."""
    if body.job_id not in app.state.jobs.index:
        raise HTTPException(404, {"error": "not_found", "message": f"{body.job_id} is not one of the job ads: "
                                                                     f"{', '.join(app.state.jobs.index)}."})
    texts = pd.DataFrame({"resume_id": [r.resume_id or f"R{i}" for i, r in enumerate(body.resumes, 1)],
                          "resume_text": [r.resume_text for r in body.resumes]})
    ranker = app.state.ranker
    ranked = ranker.rank(body.job_id, texts)
    rows = [{k: _plain(v) for k, v in r.items() if k not in ("job_id", "text_cosine")} | {"explanation": ranker.explain(r)}
            for r in ranked.to_dict("records")]
    return {"job_id": body.job_id, "job_title": app.state.jobs.loc[body.job_id, "job_title"],
            "model_version": resumes.MODEL_VERSION, "ranked": rows,
            "note": "AI-generated, for human review: a recruiter reads every resume. Name, contact details, city, "
                    "employers, college tier and personal-details lines were masked before scoring."}


# ------------------------------------------------------------------ pay bands (CX-15)
@app.get("/v1/pay/roles", response_model=list[RoleOut], tags=["pay"])
def pay_roles():
    """The roles that have a 2026 band, with the band and how many past hires the advice rests on."""
    names = _departments()
    return [{"role_id": rid, "department_id": r["department_id"], "department": names.get(r["department_id"], r["department_id"]),
             "job_level": int(r["job_level"]), "band_min_2026": int(r["band_min_2026"]),
             "band_mid_2026": int(r["band_mid_2026"]), "band_max_2026": int(r["band_max_2026"]),
             "past_hires": int(r["past_hires"])} for rid, r in app.state.pay.roles_.iterrows()]


@app.post("/v1/pay/band", response_model=PayBandOut, tags=["pay"])
def pay_band(body: PayBandIn):
    """A recommended offer range (low, mid, high) inside the role's 2026 band. Job-related inputs only: sending gender,
    age, a career gap or other personal details is refused. Advice for the hiring manager and HR."""
    try:
        return app.state.pay.recommend(body.role_id, body.prior_experience_years, body.job_level, body.market_index)
    except KeyError:
        raise HTTPException(404, {"error": "not_found", "message": f"{body.role_id} has no 2026 band. "
                                                                     "GET /v1/pay/roles lists the roles; HR sets a band first."})


# ------------------------------------------------------------------ forecast (CX-16)
@app.get("/v1/forecast", response_model=ForecastOut, tags=["forecast"])
def forecast(department_id: str = Query("ALL", pattern=r"^(ALL|D\d{2})$"),
             metric: str = Query("headcount_end", pattern="^(" + "|".join(FORECAST_METRICS) + ")$")):
    """The saved 6-month forecast with 80% ranges. Headcount for the company (ALL) and departments D01-D10;
    exits, attrition rate and hires for the company only. Totals only: no person is in it."""
    f = app.state.forecast
    rows = [r for r in f["rows"] if r["department_id"] == department_id and r["metric"] == metric]
    if not rows:
        have = sorted({r["department_id"] for r in f["rows"] if r["metric"] == metric})
        raise HTTPException(404, {"error": "not_found", "message": f"No {metric} forecast for {department_id}. "
                                                                     f"Available: {', '.join(have)}."})
    return {"model_version": f["model_version"], "trained_through": f["trained_through"], "department_id": department_id,
            "metric": metric, "method": rows[0]["method"], "note": f["note"], "rows": rows}


# ------------------------------------------------------------------ monitoring (CX-18)
@app.get("/v1/monitoring", response_model=MonitoringOut, tags=["monitoring"])
async def monitoring_status():
    """The monitor's latest result for this service: drift of the attrition model's 8 most important inputs (PSI:
    below 0.10 OK, 0.10 to 0.25 WATCH, above 0.25 ALERT) and the fairness re-runs (twin resumes, pay gaps by career
    gap). Run at start-up, so after every deploy or restart; the scheduled job runs the same checks every 6 hours, with
    the gender data too, and compares its result with this one. Group numbers only: no person is in it.
    `async` like /v1/health: it only reads a result already in memory."""
    return app.state.monitoring | {"schedule": SCHEDULE}
