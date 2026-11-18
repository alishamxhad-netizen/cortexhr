"""Request and response shapes for the CortexHR API: the anomaly service (CX-08), the chat (CX-09/10) and, since
CX-17, attrition risk, the resume screener, pay bands and the forecast.

Validation rejects input that cannot be a real record (wrong types, missing fields, 45 days in a month,
negative pay). It must NOT reject the mistakes we want to catch: a negative net pay, a 10x gross,
102 overtime hours or an 18-hour day all pass validation and get flagged by the detector instead.
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_BATCH_ROWS = 1000      # one monthly payroll run is about 430 payslips: room for growth, small enough to stay fast

ID = r"^[A-Za-z0-9_-]{1,40}$"
EMPLOYEE = r"^EMP-\d{4}$"
RUPEES = Field(ge=0, le=1e9)


class _Row(BaseModel):
    model_config = ConfigDict(extra="forbid")      # a misspelt field name is an error, not silently ignored

    employee_id: str = Field(pattern=EMPLOYEE, examples=["EMP-0405"])
    month: date = Field(description="First day of the month, e.g. 2026-09-01")

    @field_validator("month")
    @classmethod
    def first_day_of_month(cls, value: date) -> date:
        if value.day != 1:
            raise ValueError(f"month must be the first day of the month, e.g. {value.replace(day=1)}")
        return value


class AttendanceIn(_Row):
    """One employee-month from attendance_monthly_features (the skeleton's fields plus the ones the detector needs)."""
    attendance_feature_id: str = Field(pattern=ID, examples=["AF-06925"])
    scheduled_days: int = Field(ge=1, le=31)
    present_days: int = Field(ge=0, le=31)
    wfh_days: int = Field(0, ge=0, le=31)
    half_days_unpaid: int = Field(0, ge=0, le=31)
    paid_leave_days: int = Field(0, ge=0, le=31)
    unpaid_absence_days: int = Field(0, ge=0, le=31)
    longest_unpaid_streak_days: int = Field(0, ge=0, le=31)
    late_arrivals: int = Field(0, ge=0, le=31)
    avg_hours_worked: float = Field(ge=0, le=24)
    overtime_hours: float = Field(0, ge=0, le=300)
    # accepted so a whole row of the sheet can be sent, but not used by the detector
    department_id: str | None = None
    job_level: int | None = Field(None, ge=1, le=7)
    attendance_rate: float | None = Field(None, ge=0, le=1)

    @property
    def record_key(self) -> str:
        return self.attendance_feature_id

    @model_validator(mode="after")
    def days_add_up(self):
        if self.present_days > self.scheduled_days:
            raise ValueError(f"present_days ({self.present_days}) cannot be more than scheduled_days ({self.scheduled_days})")
        if self.present_days + self.paid_leave_days + self.unpaid_absence_days > self.scheduled_days:
            raise ValueError("present_days + paid_leave_days + unpaid_absence_days cannot be more than scheduled_days")
        if self.longest_unpaid_streak_days > self.unpaid_absence_days:
            raise ValueError("longest_unpaid_streak_days cannot be more than unpaid_absence_days")
        if self.late_arrivals > self.present_days:
            raise ValueError(f"late_arrivals ({self.late_arrivals}) cannot be more than present_days ({self.present_days})")
        return self


class PayrollIn(_Row):
    """One payslip from payroll_monthly_features."""
    payroll_item_id: str = Field(pattern=ID, examples=["PI-001855"])
    monthly_fixed_gross: float = Field(gt=0, le=1e9)
    payable_days: float = Field(ge=0, le=31)
    lop_days: float = Field(0, ge=0, le=31)
    overtime_hours_paid: float = Field(0, ge=0, le=744)
    overtime_pay: float = RUPEES
    variable_pay: float = RUPEES
    variable_pay_type: Literal["Performance Bonus", "Sales Incentive", "Festival Bonus", "Spot Award"] | None = None
    gross_pay: float = RUPEES
    pf_employee: float = RUPEES
    esi_employee: float = RUPEES
    professional_tax: float = RUPEES
    tds: float = RUPEES
    other_deductions: float = RUPEES
    total_deductions: float = RUPEES
    net_pay: float = Field(ge=-1e9, le=1e9, description="May be negative: that is one of the mistakes we catch")
    # accepted so a whole row of the sheet can be sent, but not used by the detector
    run_id: str | None = None
    department_id: str | None = None
    role_id: str | None = None
    job_level: int | None = Field(None, ge=1, le=7)
    overtime_eligible: Literal["Y", "N"] | None = None

    @property
    def record_key(self) -> str:
        return self.payroll_item_id

    @model_validator(mode="after")
    def days_add_up(self):
        if self.payable_days + self.lop_days > 31:
            raise ValueError("payable_days + lop_days cannot be more than 31")
        return self


class _Batch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [r.record_key for r in self.rows]
        repeated = sorted({i for i in ids if ids.count(i) > 1})
        if repeated:
            raise ValueError(f"each record id may appear only once per batch; repeated: {repeated[:5]}")
        return self


class AttendanceBatchIn(_Batch):
    rows: list[AttendanceIn] = Field(min_length=1, max_length=MAX_BATCH_ROWS)


class PayrollBatchIn(_Batch):
    rows: list[PayrollIn] = Field(min_length=1, max_length=MAX_BATCH_ROWS)


class AnomalyOut(BaseModel):
    """Exactly the columns of the kit's sample_anomaly_results sheet."""
    result_id: str = Field(examples=["AN-0001"])
    source_dataset: Literal["attendance_monthly_features", "payroll_monthly_features"]
    record_id: str
    employee_id: str
    period: str = Field(examples=["2025-08-01"])
    anomaly_score: float = Field(ge=0, le=1, description="0 to 1; higher means more unusual (1.0 = a rule was broken)")
    flagged: Literal["Y", "N"]
    reason_code: str | None = Field(description="Machine reason code; empty when nothing is flagged")
    reason_text: str = Field(description="One plain sentence a payroll clerk understands")
    money_at_risk: float | None = Field(description="Rupees at risk (payroll flags only)")
    model_version: str = Field(examples=["iforest-payroll-1.0"])
    scored_at: str = Field(examples=["2026-10-28 09:00:00"])


class BatchOut(BaseModel):
    model_version: str
    scored_at: str
    rows_scored: int
    rows_flagged: int
    money_at_risk_total: float
    results: list[AnomalyOut] = Field(description="Flags ranked by money at risk (plus normal rows if include_unflagged=true)")


class ChatIn(BaseModel):
    """One chat message. WHO is asking comes from the X-Demo-User header (the login), never from this body."""
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=500, examples=["how many casual leaves do I have left"])
    session_id: str = Field(pattern=ID, examples=["demo-001"],
                            description="Keep the same id for a whole conversation: the bot remembers slots per session")
    user_role: Literal["EMPLOYEE", "HR", "ADMIN"] | None = Field(
        None, description="Optional. Can only LOWER your access (an HR user may ask as EMPLOYEE), never raise it")

    @field_validator("message")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message cannot be empty or only spaces")
        return value.strip()

    @field_validator("user_role", mode="before")
    @classmethod
    def upper_case_role(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


class ChatOut(BaseModel):
    """The skeleton's fields (intent, reply, slots) plus what makes the answer traceable."""
    intent: str = Field(description='The understood intent, or "fallback" when the bot is not sure')
    reply: str
    slots: dict = Field(default_factory=dict, description="The details used: month, leave type, department, job title, "
                                                          "period, employee (remembered across the session)")
    confidence: float = Field(ge=0, le=1, description="The model's probability for the intent on this message alone")
    source: str = Field(description='Where the reply came from: "hr_service", "ai_service", "directory", "faq:FAQ-02", '
                                    '"policy_summary", "template", "clarify" (the bot asks a question), "refused", '
                                    '"not_allowed", "login_required", "own_records_only", "not_found", '
                                    '"service_error", "not_available_yet" or "fallback"')
    fallback: bool
    turn_type: str = Field(description='"new", "follow-up" (uses the last topic), "answer" (to the bot\'s question) '
                                       'or "shortcut" (hi / thanks / bye)')
    role: str = Field(description="The role used for permissions: from the login, or ANONYMOUS without one")
    data_calls: list[str] = Field(description="Every data call made for this reply (empty for small talk and FAQs)")
    model_version: str


# ------------------------------------------------------------------ CX-17: attrition risk (CX-14), resumes (CX-11/12),
#                                                                     pay bands (CX-15), forecast (CX-16)
class RiskOut(BaseModel):
    """One row of the sample_attrition_risk format."""
    prediction_id: str
    employee_id: str
    department_id: str
    as_of_date: str
    risk_score_12m: float = Field(ge=0, le=1)
    risk_band: Literal["High", "Medium", "Low"]
    top_reason_1: str
    top_reason_2: str
    top_reason_3: str
    model_version: str
    model_note: str


class RiskListOut(BaseModel):
    model_version: str
    as_of: str
    matching: int = Field(description="People who match the filters")
    returned: int
    rows: list[RiskOut] = Field(description="Highest score first")


class ResumeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")      # name, gender, age, city... are never accepted as fields

    resume_id: str | None = Field(None, pattern=ID, description="Your own id; R1, R2... in order if left out")
    resume_text: str = Field(min_length=30, max_length=20_000,
                             description="The resume as plain text. Name, email, city, employers, college tier and "
                                         "personal-details lines are masked before anything is scored")


class ResumeRankIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(pattern=r"^J\d{2}$", examples=["J03"], description="One of the 10 job ads (GET /v1/resumes/jobs)")
    resumes: list[ResumeIn] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [r.resume_id for r in self.resumes if r.resume_id]
        if len(ids) != len(set(ids)):
            raise ValueError("resume_id values must be unique")
        return self


class ResumeScoreOut(BaseModel):
    rank: int
    resume_id: str
    score: float = Field(ge=0, le=100, description="Out of 100: required skills 50 + nice-to-have 20 + wording match 30")
    points_required: float
    points_nice: float
    points_text: float
    required_found: list[str]
    required_missing: list[str]
    nice_found: list[str]
    years_found: float | None = Field(description="Shown, never scored (more years would mostly reward age)")
    min_years: int
    meets_min_years: bool | None
    explanation: str


class ResumeRankOut(BaseModel):
    job_id: str
    job_title: str
    model_version: str
    ranked: list[ResumeScoreOut]
    note: str


class JobOut(BaseModel):
    job_id: str
    job_title: str
    department_id: str
    job_level: int
    min_experience_years: int
    required_skills: list[str]
    nice_to_have_skills: list[str]


PROTECTED = ("gender", "sex", "age", "date_of_birth", "career_gap_months", "career_gap", "marital_status", "religion",
             "caste", "name", "candidate_name", "current_salary", "location", "work_location", "education")


class PayBandIn(BaseModel):
    """Job-related inputs only. Anything else is refused, and a protected detail gets its own clear message."""
    model_config = ConfigDict(extra="forbid")

    role_id: str = Field(pattern=r"^R\d{3}$", examples=["R002"], description="A role with a 2026 band (GET /v1/pay/roles)")
    prior_experience_years: float = Field(ge=0, le=45, examples=[4])
    job_level: int | None = Field(None, ge=1, le=5, description="Default: the role's own level")
    market_index: float = Field(1.0, gt=0.5, le=3.0, description="1.0 = April 2026 prices; 1.055 a year later")

    @model_validator(mode="before")
    @classmethod
    def no_protected_details(cls, data):
        if isinstance(data, dict):
            sent = [k for k in data if str(k).lower() in PROTECTED]
            if sent:
                raise ValueError(f"{', '.join(sent)} is never used: a band depends only on the role, its level and "
                                 "prior experience, so the same job gets the same band whoever asks")
        return data


class RoleBand(BaseModel):
    min: int
    mid: int
    max: int


class PayBandOut(BaseModel):
    role_id: str
    job_level: int
    prior_experience_years: float
    low: int
    mid: int
    high: int
    role_band_2026: RoleBand
    based_on_past_hires_in_role: int
    model_version: str
    note: str


class RoleOut(BaseModel):
    role_id: str
    department_id: str
    department: str
    job_level: int
    band_min_2026: int
    band_mid_2026: int
    band_max_2026: int
    past_hires: int


FORECAST_METRICS = ("headcount_end", "exits", "attrition_rate_monthly_pct", "hires")


class ForecastRow(BaseModel):
    forecast_id: str
    metric: str
    department_id: str
    forecast_month: str
    forecast_value: float
    lower_80: float
    upper_80: float


class ForecastOut(BaseModel):
    model_version: str
    trained_through: str
    department_id: str
    metric: str
    method: str
    note: str
    rows: list[ForecastRow]


# ------------------------------------------------------------------ CX-18 monitoring
Verdict = Literal["OK", "WATCH", "ALERT"]


class AcknowledgedOut(BaseModel):
    feature: str
    until: str
    owner: str
    reason: str
    max_psi_vs_last_year: float
    psi_vs_last_year: float | None
    holds: bool
    why_not: str | None


class DriftFeatureOut(BaseModel):
    feature: str
    label: str
    model_share_pct: float = Field(description="share of the attrition model's total |SHAP| on the 2026 batch")
    psi: float
    verdict: Verdict = Field(description="PSI below 0.10 OK, 0.10 to 0.25 WATCH, above 0.25 ALERT")
    counts_as: Verdict = Field(description="the verdict after an acknowledgement (an acknowledged ALERT counts as WATCH)")
    missing_reference_pct: float
    missing_current_pct: float
    missing_verdict: Verdict
    mean_reference: float
    mean_current: float
    acknowledged: AcknowledgedOut | None


class DriftOut(BaseModel):
    status: Verdict
    reference: str
    current: str
    same_date_last_year_rows: int
    features: list[DriftFeatureOut]
    counts: dict[str, int]


class TwinsOut(BaseModel):
    status: Verdict
    model_version: str
    pairs: int
    comparisons: int
    largest_gap_points: float
    mean_gap_points: float
    pairs_with_a_gap: int
    most_people_between: int
    own_job: dict[str, float | int]
    worst: list[dict[str, str | float | int]]
    rule: str


class PayGapRowOut(BaseModel):
    compare: str
    by: str
    status: Literal["OK", "WATCH", "ALERT", "SKIPPED"]
    people: str | None = None
    model_like_for_like: float | None = None
    model_raw: float | None = None
    past_offers_like_for_like: float | None = None
    why: str | None = None


class PayGapsOut(BaseModel):
    status: Verdict
    model_version: str
    hires: int
    comparisons: list[PayGapRowOut]
    gender_checked: bool
    rule: str


class FairnessOut(BaseModel):
    status: Verdict
    twins: TwinsOut
    pay: PayGapsOut


class MonitoringOut(BaseModel):
    monitor_version: str
    status: Verdict = Field(description="the worst check: OK < WATCH < ALERT")
    checked_at: str
    where: str
    seconds: float
    summary: list[str]
    drift: DriftOut
    fairness: FairnessOut
    thresholds: dict
    data: dict[str, str] = Field(description="fingerprints of the input files (first 12 characters of their MD5)")
    models: dict[str, str]
    if_alert: list[str] = Field(description="the 4-step plan for an ALERT")
    schedule: str
