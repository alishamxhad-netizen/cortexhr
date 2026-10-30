"""Request and response shapes for the anomaly service (CX-08).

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
