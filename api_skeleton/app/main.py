"""CortexHR API. Every endpoint is a promise: the 501s are filled in task by task.

CX-08: the anomaly service.  CX-09: POST /v1/chat (intent + reply, safe fallback).
CX-10: /v1/chat remembers each conversation (session_id), fills slots, looks up the signed-in user's records in the
mock HR service (header X-Demo-User) and enforces who may ask what.
CX-14: GET /v1/attrition/risk/{employee_id}: score, band and 3 plain-English reasons (HR / Admin only).
* POST /v1/anomaly/attendance        one employee-month  -> one row in the official format
* POST /v1/anomaly/payroll           one payslip         -> one row in the official format
* POST /v1/anomaly/{kind}/batch      up to 1,000 rows    -> flags ranked by money at risk
* POST /v1/chat                      one chat turn (header X-Demo-User = the signed-in employee id)
* GET  /v1/attrition/risk/{id}       one employee's risk from the 2026 batch (header X-Demo-User: an HR or ADMIN id)
* GET  /v1/health                    which models are loaded, when, and how many times

Models are read from models/ ONCE, when the app starts (lifespan), never per request.
Run from the repo folder:   python -m uvicorn api_skeleton.app.main:app --port 8000      then open /docs
The chat needs the mock HR service too:   cd mock_services   then   python -m uvicorn mock_server:app --port 9000
"""
from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # the repo folder, so `cortexhr` imports

from cortexhr import chat, dialogue, explain, hr_services, scoring  # noqa: E402

from .schemas import (MAX_BATCH_ROWS, AnomalyOut, AttendanceBatchIn, AttendanceIn, BatchOut,  # noqa: E402
                      ChatIn, ChatOut, PayrollBatchIn, PayrollIn)

API_VERSION = "0.14.0"
MAX_BODY_BYTES = 2_000_000          # 2 MB: a full 1,000-row batch is about 0.6 MB


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.bundles = scoring.load_bundles()       # the only place models are read from disk
    app.state.chatbot = chat.load_chatbot()          # CX-09: the intent model, also loaded once
    # CX-10: conversations. HR records come from the mock HR service (CORTEXHR_HR_URL, default port 9000).
    app.state.dialogue = dialogue.DialogueManager(app.state.chatbot, hr=hr_services.HRClient(),
                                                  ai=hr_services.AIServices(app.state.bundles))
    app.state.risk = explain.batch_report()          # CX-14: attrition-v2 scores and explains the 2026 batch once
    yield
    app.state.dialogue.hr.http.close()
    app.state.bundles = app.state.chatbot = app.state.dialogue = app.state.risk = None


app = FastAPI(title="CortexHR API", version=API_VERSION, lifespan=lifespan,
              description="Fictional training project for Zenith Nova Technologies. Every output is a support "
                          "signal for human review, never a decision.")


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


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    """Refuse oversized requests before reading them (a full 1,000-row batch is about 0.6 MB)."""
    size = request.headers.get("content-length")
    if size and size.isdigit() and int(size) > MAX_BODY_BYTES:
        return JSONResponse(status_code=413, content={
            "error": "request_too_large",
            "message": f"Requests are limited to {MAX_BODY_BYTES // 1_000_000} MB. Split the batch into smaller calls."})
    return await call_next(request)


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


# ------------------------------------------------------------------ endpoints
@app.get("/v1/health")
def health():
    bundles = app.state.bundles
    return {
        "status": "ok", "service": "cortexhr", "api_version": API_VERSION, "models_loaded_times": scoring.LOAD_COUNT,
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
        "attrition": {k: app.state.risk[k] for k in ["model_version", "as_of", "rows", "loaded_at", "rebuilt_on_load"]},
        "limits": {"batch_rows": MAX_BATCH_ROWS, "request_bytes": MAX_BODY_BYTES},
    }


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


# ------------------------------------------------------------------ CX-14: attrition risk, explained
class RiskOut(BaseModel):
    """One row of the sample_attrition_risk format."""
    prediction_id: str
    employee_id: str
    department_id: str
    as_of_date: str
    risk_score_12m: float = Field(ge=0, le=1)
    risk_band: str
    top_reason_1: str
    top_reason_2: str
    top_reason_3: str
    model_version: str
    model_note: str


@app.get("/v1/attrition/risk/{employee_id}", response_model=RiskOut, tags=["attrition"])
def attrition_risk(employee_id: str, x_demo_user: str | None = Header(None, description="The signed-in employee id: "
                                                                                          "HR or ADMIN only (see demo_users.csv)")):
    """One employee's attrition risk from the 2026 batch: score, band (High = top 10%, Medium = next 20%) and the
    3 drivers that raised the score, in plain English. HR and Admin only, because an individual risk score is
    sensitive. Every answer needs human review."""
    users = app.state.dialogue.users
    if x_demo_user is None or x_demo_user not in users:
        raise HTTPException(401, {"error": "not_signed_in",
                                  "message": "Send X-Demo-User with an HR or ADMIN employee id from demo_users.csv."})
    if users[x_demo_user] not in ("HR", "ADMIN"):
        raise HTTPException(403, {"error": "not_allowed", "message": "Individual attrition risk is for HR and Admin only."})
    report = app.state.risk["report"]
    if employee_id not in report.index:
        raise HTTPException(404, {"error": "not_found", "message": f"{employee_id} is not in the {app.state.risk['as_of']} "
                                                                     f"batch of {app.state.risk['rows']} active employees."})
    return report.loc[employee_id].to_dict()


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
