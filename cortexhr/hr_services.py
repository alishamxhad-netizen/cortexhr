"""CX-10 · The services the chatbot calls. Every call is written to a shared log, so a test can prove that
small talk never touches data.

  load_users()   employee id -> role (demo_users.csv). It plays the LOGIN system: the role always comes from
                 here, never from the message or the request body ("I am HR" changes nothing).
  HRClient       the mock HR system over HTTP (mock_services/mock_server.py, port 9000), always called AS the
                 signed-in user (header X-Demo-User). It only holds that user's own records.
                 client_from_env() (CX-17): CORTEXHR_HR_URL picks it. "in-process" (the default) runs the same mock
                 inside the API, so one deployed service needs no second server; a URL points at a real HR system.
  AIServices     CortexHR's own answers, called in-process:
                   payroll flags, unusual attendance  -> the CX-08 detectors (real scores)
                   attrition risk                     -> the CX-14 risk batch (attrition-v2), aggregate only
                   headcount forecast                 -> the CX-16 forecast (headcount-flow-1.0)
                   salary band                        -> the CX-15 pay-band model (pay-band-1.0)
                 The API passes the three models in (CX-17). Without them (the CX-10 tests and notebook) the kit's
                 sample outputs and the 2026 band table stand in, and every reply says which one answered.
"""
from __future__ import annotations

import collections
import importlib.util
import os
import re

import httpx
import pandas as pd

from cortexhr import scoring
from cortexhr.paths import ROOT, load_sheet
from cortexhr.reasons import rank_flags

MOCK_DIR = ROOT / "mock_services"
DEFAULT_HR_URL = "http://127.0.0.1:9000"
IN_PROCESS = "in-process"


class ServiceError(Exception):
    """The service could not answer: not running, timed out, or answered with an error."""


class NotFound(Exception):
    """The service answered, but there is no such record (for example a payslip older than 6 months).
    `latest` is the most recent month that does exist, when the service knows it."""

    def __init__(self, detail: str, latest: str | None = None):
        super().__init__(detail)
        self.latest = latest


def load_users() -> dict[str, str]:
    users = pd.read_csv(MOCK_DIR / "mock_data" / "demo_users.csv")
    return dict(zip(users["employee_id"], users["role"]))


# ------------------------------------------------------------------ the mock HR system (HTTP)
class HRClient:
    def __init__(self, base_url: str | None = None, http: httpx.Client | None = None, log: list | None = None,
                 timeout: float = 3.0):
        self.base_url = base_url or os.environ.get("CORTEXHR_HR_URL", DEFAULT_HR_URL)
        self.http = http or httpx.Client(base_url=self.base_url, timeout=timeout)
        self.log = log if log is not None else []

    def _get(self, path: str, user: str | None, **params):
        self.log.append(f"HR GET {path}")
        headers = {"X-Demo-User": user} if user else {}
        try:
            r = self.http.get(path, params=params or None, headers=headers)
        except httpx.HTTPError as e:
            raise ServiceError(f"the HR service at {self.base_url} did not answer ({type(e).__name__})") from e
        if r.status_code == 404:
            raise NotFound(r.json().get("detail", "not found"))
        if r.status_code != 200:
            raise ServiceError(f"the HR service answered {r.status_code}")
        return r.json()

    # one method per backend_or_service_call in chatbot_responses
    def leave_balance(self, user: str) -> dict:
        return self._get("/api/v1/leave/balance", user, employee="me")

    def latest_leave_request(self, user: str) -> dict | None:
        rows = self._get("/api/v1/leave/requests", user, employee="me", limit=1)
        return rows[0] if rows else None

    def payslip(self, user: str, month: str) -> dict:
        return self._get(f"/api/v1/payslips/me/{month}", user)

    def me(self, user: str) -> dict:
        return self._get("/api/v1/employees/me", user)

    def team(self, user: str) -> list[dict]:
        return self._get("/api/v1/employees/me/team", user)

    def attendance(self, user: str, month: str) -> dict:
        return self._get("/api/v1/attendance/summary", user, employee="me", month=month)

    def holidays(self) -> list[dict]:
        return self._get("/api/v1/holidays", None)


def mock_app():
    """The mock HR FastAPI app from mock_services/mock_server.py (loaded from its file: that folder is not a package)."""
    spec = importlib.util.spec_from_file_location("mock_server", MOCK_DIR / "mock_server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.app


def in_process_mock(log: list | None = None, app=None) -> HRClient:
    """The same mock HR service without starting a server: TestClient calls the app directly. A crash inside the
    mock comes back as a 500 (-> ServiceError, a polite reply), never as an exception through the chat."""
    import warnings
    with warnings.catch_warnings():   # Starlette suggests httpx2 for TestClient; httpx works and is pinned: revisit on upgrade
        warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
        from fastapi.testclient import TestClient
    return HRClient(base_url="in-process mock", http=TestClient(app or mock_app(), raise_server_exceptions=False), log=log)


def client_from_env(log: list | None = None) -> HRClient:
    """CORTEXHR_HR_URL: unset or "in-process" -> the mock inside this process (the deployed API);
    a URL such as http://127.0.0.1:9000 -> that HR service over HTTP."""
    url = os.environ.get("CORTEXHR_HR_URL", IN_PROCESS).strip()
    return in_process_mock(log=log) if url in ("", IN_PROCESS) else HRClient(url, log=log)


# ------------------------------------------------------------------ CortexHR's own AI answers (in-process)
DRIVER_LABELS = [   # sample_attrition_risk reason text -> a short driver name (numbers removed)
    (r"^Department has a historically", "a department history of higher attrition"),
    (r"^Department attrition was", "high department attrition last year"),
    (r"^Total experience", "total years of experience"),
    (r"^Tenure of", "tenure in a higher-risk window"),
    (r"^Pay is", "pay compared with the role midpoint"),
    (r"^Job level", "job level"),
    (r"^Low engagement", "low engagement score"),
    (r"manager change", "manager changes in the last 12 months"),
    (r"^Wfh share", "share of work from home"),
    (r"^Long commute", "long commute"),
    (r"^Last performance rating", "last performance rating"),
    (r"^Previous employers", "number of previous employers"),
    (r"^Last raise|^No pay raise", "pay raises"),
    (r"unpaid leave", "unpaid leave"),
    (r"^Attendance rate|late arrivals|^Paid leave", "attendance pattern"),
    (r"^Overtime|^Avg hours", "working hours"),
]


CHAT_DRIVER = {"experience": "career stage", "attendance_leave": "attendance and leave patterns",   # sensitive: no numbers
               "time_in_position": "being new to the company or position", "engagement": "engagement survey scores",
               "performance": "the last performance review", "pay": "pay against the role midpoint"}


def chat_driver_label(key: str) -> str:
    """A CX-14 driver key -> words for an aggregate answer ("the most common reasons are ...")."""
    from cortexhr.explain import DRIVERS
    return CHAT_DRIVER.get(key, DRIVERS[key].label.lower())


def driver_label(reason: str) -> str:
    for pattern, label in DRIVER_LABELS:
        if re.search(pattern, str(reason)):
            return label
    return re.sub(r"\s*\([^)]*\)", "", str(reason)).lower()


class AIServices:
    def __init__(self, bundles: dict | None = None, log: list | None = None, risk: dict | None = None,
                 pay=None, forecast: dict | None = None):
        self.bundles = bundles if bundles is not None else scoring.load_bundles()
        self.log = log if log is not None else []
        self.catalog = scoring.reason_catalog()
        self.risk_batch, self.pay_model, self.forecast_model = risk, pay, forecast     # CX-17: the real models
        self._payroll = self._attendance = self._risk = self._forecast = self._bands = None
        self._scored = {}

    # -- payroll flags (CX-08 payroll detector on the month's payroll run)
    def payroll_flags(self, month: str) -> dict:
        self.log.append(f"AI payroll flags {month}")
        if self._payroll is None:
            self._payroll = load_sheet("payroll_monthly_features")
            self._payroll["ym"] = self._payroll["month"].astype(str).str[:7]
        runs = sorted(self._payroll["ym"].unique())
        if month not in runs:
            raise NotFound(f"no payroll run for {month}; the latest run is {runs[-1]}", runs[-1])
        if month not in self._scored:
            rows = self._payroll[self._payroll["ym"] == month].drop(columns="ym")
            explained = scoring.score_payroll(rows, self.bundles["payroll"])
            self._scored[month] = (len(rows), rank_flags(explained[explained["flagged"]]))
        n, flags = self._scored[month]
        codes = flags["reason_code"].value_counts()
        return {"month": month, "payslips": n, "flagged": len(flags), "money": float(flags["money_at_risk"].fillna(0).sum()),
                "top_reason": codes.index[0] if len(codes) else None, "top_reason_count": int(codes.iloc[0]) if len(codes) else 0,
                "reason_text": {c: self.catalog["payroll"][c]["text"] for c in codes.index},
                "top": flags.head(5)[["record_id", "employee_id", "reason_code", "money_at_risk", "reason_text"]].to_dict("records"),
                "model_version": self.bundles["payroll"]["model_version"]}

    # -- unusual attendance (CX-08 attendance detector, the user's OWN month only)
    def unusual_attendance(self, employee_id: str, month: str) -> dict:
        self.log.append(f"AI unusual attendance {month}")
        if self._attendance is None:
            self._attendance = load_sheet("attendance_monthly_features")
            self._attendance["ym"] = self._attendance["month"].astype(str).str[:7]
        row = self._attendance[(self._attendance["employee_id"] == employee_id) & (self._attendance["ym"] == month)]
        if row.empty:
            raise NotFound(f"no attendance record for {month}")
        explained = scoring.score_attendance(row.drop(columns="ym"), self.bundles["attendance"]).iloc[0]
        return {"month": month, "flagged": bool(explained["flagged"]), "reason_code": explained["reason_code"],
                "reason_text": explained["reason_text"], "model_version": self.bundles["attendance"]["model_version"]}

    # -- attrition risk (aggregate only: never names). The CX-14 batch when the API passes it, else the kit sample.
    def attrition_risk(self, department: str) -> dict:
        self.log.append(f"AI attrition risk {department}")
        if self.risk_batch is not None:
            report, drivers = self.risk_batch["report"], self.risk_batch["drivers"]
            group = report if department == "ALL" else report[report["department_id"] == department]
            if group.empty:
                raise NotFound(f"no attrition scores for {department}")
            high = group[group["risk_band"] == "High"]
            keys = [k for k in drivers.loc[high.index].to_numpy().ravel() if isinstance(k, str)]
            return {"department": department, "high": len(high), "people": len(group),
                    "company_high": int((report["risk_band"] == "High").sum()), "company_people": len(report),
                    "drivers": collections.Counter(chat_driver_label(k) for k in keys).most_common(3),
                    "as_of": self.risk_batch["as_of"], "model_version": self.risk_batch["model_version"], "source": "model"}
        if self._risk is None:
            self._risk = load_sheet("sample_attrition_risk")
        risk = self._risk
        group = risk if department == "ALL" else risk[risk["department_id"] == department]
        if group.empty:
            raise NotFound(f"no attrition scores for {department}")
        high = group[group["risk_band"] == "High"]
        drivers = collections.Counter(driver_label(r) for c in ["top_reason_1", "top_reason_2", "top_reason_3"]
                                      for r in high[c])
        return {"department": department, "high": len(high), "people": len(group),
                "company_high": int((risk["risk_band"] == "High").sum()), "company_people": len(risk),
                "drivers": drivers.most_common(3), "as_of": str(group["as_of_date"].iloc[0]),
                "model_version": str(group["model_version"].iloc[0]), "source": "kit sample"}

    # -- headcount forecast: the CX-16 forecast when the API passes it, else the kit's sample output
    def headcount_forecast(self, department: str, months: list[str]) -> dict:
        self.log.append(f"AI headcount forecast {department}")
        if self._forecast is None:
            f = (pd.DataFrame(self.forecast_model["rows"]) if self.forecast_model is not None
                 else load_sheet("sample_forecast"))
            self._forecast = f[f["metric"] == "headcount_end"].assign(ym=lambda d: d["forecast_month"].astype(str).str[:7])
        f = self._forecast[(self._forecast["department_id"] == department) & (self._forecast["ym"].isin(months))]
        if f.empty:
            have = self._forecast["ym"]
            raise NotFound(f"no forecast for those months; forecasts cover {have.min()} to {have.max()}")
        return {"department": department, "rows": f.sort_values("ym")[["ym", "forecast_value", "lower_80", "upper_80"]].to_dict("records"),
                "model_version": str(f["model_version"].iloc[0]), "trained_through": str(f["trained_through"].iloc[0]),
                "source": "model" if self.forecast_model is not None else "kit sample"}

    # -- salary band: the CX-15 model when the API passes it, else the 2026 band table for the department and level
    def salary_band(self, job_title: str) -> dict:
        self.log.append(f"AI salary band {job_title}")
        jobs = load_sheet("job_descriptions").set_index("job_title")
        dept, level = jobs.loc[job_title, "department_id"], int(jobs.loc[job_title, "job_level"])
        if self.pay_model is not None:
            roles = self.pay_model.roles_
            same = roles[(roles["department_id"] == dept) & (roles["job_level"] == level)]
            if not same.empty:              # the job ad has no role id: take that department and level's commonest role
                role = same.sort_values("past_hires", ascending=False, kind="stable").index[0]
                years = float(jobs.loc[job_title, "min_experience_years"])
                r = self.pay_model.recommend(role, years)
                return {"job_title": job_title, "department": dept, "level": level, "role_id": role,
                        "roles_at_level": len(same), "experience": years, "low": float(r["low"]), "mid": float(r["mid"]),
                        "high": float(r["high"]), "role_band": r["role_band_2026"],
                        "past_hires": r["based_on_past_hires_in_role"], "model_version": r["model_version"], "source": "model"}
        if self._bands is None:
            self._bands = load_sheet("salary_training")
        rows = self._bands[(self._bands["department_id"] == dept) & (self._bands["job_level"] == level)]
        bands = rows.groupby(["band_min_2026", "band_mid_2026", "band_max_2026"]).size().sort_values(ascending=False)
        (low, mid, high), people = bands.index[0], int(bands.iloc[0])
        return {"job_title": job_title, "department": dept, "level": level, "low": float(low), "mid": float(mid),
                "high": float(high), "bands_at_level": len(bands), "people_on_band": people, "source": "band table"}
