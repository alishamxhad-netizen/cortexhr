"""Tests for CX-07: reason codes, plain sentences, money at risk and the official format.

They never need the vault. The '20-row test' checks 20 flags the way a clerk would read them.
"""
import re

import numpy as np
import pandas as pd
import pytest

from cortexhr import payroll as pr
from cortexhr import reasons as rs
from cortexhr.paths import load_sheet

SCORED_AT = "2026-10-27 09:00:00"


@pytest.fixture(scope="module")
def sample():
    return load_sheet("sample_anomaly_results")


@pytest.fixture(scope="module")
def explained():
    return rs.explain_all(load_sheet("attendance_monthly_features"), load_sheet("payroll_monthly_features"))


@pytest.fixture(scope="module")
def official(explained):
    return rs.official_table(explained, SCORED_AT)


# ------------------------------------------------------------------ hand-made payslips
def payslip(**kw):
    """A correct payslip: 30-day month, Rs 52,000 fixed, 2 overtime hours (Rs 1,000), PF Rs 1,800, PT Rs 200."""
    base = dict(payroll_item_id="PI-X", run_id="PR-2026-06", employee_id="EMP-X", month="2026-06-01",
                department_id="D01", role_id="R001", job_level=1, overtime_eligible="Y",
                monthly_fixed_gross=52000.0, payable_days=30.0, lop_days=0.0, overtime_hours_paid=2.0,
                overtime_pay=1000.0, variable_pay=0.0, variable_pay_type=None, gross_pay=53000.0,
                pf_employee=1800.0, esi_employee=0.0, professional_tax=200, tds=0.0, other_deductions=0,
                total_deductions=2000.0, net_pay=51000.0)
    base.update(kw)
    return base


def months_of_payslips(n=5):
    """n correct payslips for one employee, Feb 2026 onwards, every day of the month paid."""
    months = pd.date_range("2026-02-01", periods=n, freq="MS")
    return [payslip(payroll_item_id=f"PI-{i}", month=m.strftime("%Y-%m-%d"), payable_days=float(m.days_in_month))
            for i, m in enumerate(months)]


def explain_last(n=5, **last):
    """Explain the last of n payslips after changing it with **last."""
    rows = months_of_payslips(n)
    rows[-1].update(last)
    df = pd.DataFrame(rows)
    out = rs.explain_payroll(df, pr.detect(df, contamination=0.2))
    return out.set_index("record_id").loc[f"PI-{n - 1}"]


# ------------------------------------------------------------------ formatting
@pytest.mark.parametrize("amount, text", [(999, "Rs 999"), (157943.2, "Rs 1,57,943"), (100000, "Rs 1,00,000"),
                                          (12345678, "Rs 1,23,45,678"), (2823640.5, "Rs 28,23,641"), (-4210.9, "Rs 4,211")])
def test_indian_rupee_format(amount, text):
    assert rs.inr(amount) == text


def test_month_name():
    assert rs.month_name("2025-05-01") == "May 2025"


# ------------------------------------------------------------------ money at risk on hand-made payslips
@pytest.mark.parametrize("change, code, money", [
    (dict(gross_pay=530000.0, net_pay=528000.0), "GROSS_ABOVE_NORM", 530000 - 53000),
    (dict(gross_pay=53000 * 0.88, net_pay=53000 * 0.88 - 2000), "GROSS_BELOW_EXPECTED", 53000 * 0.12),
    (dict(pf_employee=0.0, total_deductions=200.0, net_pay=52800.0), "PF_NOT_DEDUCTED", 1800),
    (dict(overtime_hours_paid=60.0, overtime_pay=30000.0, gross_pay=82000.0, net_pay=80000.0),
     "OVERTIME_ABOVE_CAP", 30000 - 2 * 52000 / 208 * 50),
    (dict(tds=60000.0, total_deductions=62000.0, net_pay=53000 - 62000.0), "NEGATIVE_NET_PAY", 60000),
])
def test_money_at_risk_is_the_gap_between_paid_and_expected(change, code, money):
    row = explain_last(**change)
    assert row["reason_code"] == code
    assert row["money_at_risk"] == pytest.approx(money, abs=1)


def test_duplicate_puts_the_whole_net_pay_at_risk():
    rows = months_of_payslips(4)
    df = pd.DataFrame(rows + [dict(rows[-1], payroll_item_id="PI-COPY")])
    out = rs.explain_payroll(df, pr.detect(df, contamination=0.2)).set_index("record_id")
    assert out.loc["PI-COPY", "reason_code"] == "DUPLICATE_PAYMENT"
    assert out.loc["PI-COPY", "money_at_risk"] == pytest.approx(51000)
    assert "paid twice" in out.loc["PI-COPY", "reason_text"]


def test_zero_pay_puts_the_missing_take_home_at_risk():
    row = explain_last(gross_pay=0.0, total_deductions=0.0, net_pay=0.0)
    assert row["reason_code"] == "ZERO_PAY"
    assert 45000 < row["money_at_risk"] < 53000          # re-calculated gross less usual deductions


# ------------------------------------------------------------------ official format
def test_columns_and_types_match_the_sample_sheet(official, sample):
    assert list(official.columns) == list(sample.columns)
    for col in sample.columns:
        assert official[col].dtype.kind == sample[col].dtype.kind, col


def test_official_values_follow_the_sample_conventions(official):
    assert official["result_id"].str.fullmatch(r"AN-\d{4}").all() and official["result_id"].is_unique
    assert (official["flagged"] == "Y").all() and (official["scored_at"] == SCORED_AT).all()
    assert official["period"].str.fullmatch(r"\d{4}-\d{2}-01").all()
    assert official["anomaly_score"].between(0, 1).all()
    pay = official["source_dataset"] == "payroll_monthly_features"
    assert (official.loc[pay, "money_at_risk"] > 0).all()          # every payroll flag has a rupee amount
    assert official.loc[~pay, "money_at_risk"].isna().all()        # attendance rows: blank, as in the sample


def test_every_flag_has_a_known_reason_and_a_clear_sentence(explained):
    known = set(pr.REASONS) | {"NO_ATTENDANCE", "IMPOSSIBLE_HOURS", "LONG_UNPAID_ABSENCE", "FREQUENT_LATE", "PATTERN_SHIFT"}
    assert explained["reason_code"].isin(known).all()
    problems = explained["reason_text"].map(rs.sentence_problems)
    assert problems.str.len().eq(0).all(), explained.loc[problems.str.len() > 0, "reason_text"].head().tolist()


def test_model_only_flags_ask_for_a_check_instead_of_blaming_the_model(explained):
    model_only = explained[explained["reason_code"].isin(["STATISTICAL_OUTLIER", "PATTERN_SHIFT"])]
    assert len(model_only) > 0
    assert model_only["reason_text"].str.contains("please (?:check|confirm)").all()
    rule_hits = explained[~explained["reason_code"].isin(["STATISTICAL_OUTLIER", "PATTERN_SHIFT"])]
    assert not rule_hits["reason_text"].str.contains("please").any()       # proven facts, not requests
    assert rule_hits["reason_text"].str.contains(r"\d").all()             # every fact comes with a number


# ------------------------------------------------------------------ ranking
def test_flags_are_ranked_by_money_at_risk(official):
    money = official["money_at_risk"]
    known = money.dropna()
    assert known.is_monotonic_decreasing
    assert money.isna().sum() == 0 or money.notna().idxmin() > known.index.max()   # blanks come last


def test_same_money_is_broken_by_share_of_pay_then_certainty():
    flags = pd.DataFrame({
        "record_id": ["a", "b", "c", "d"], "money_at_risk": [1800.0, 1800.0, 1800.0, np.nan],
        "share_of_usual_pay": [0.01, 0.09, 0.09, np.nan], "rule_flag": [True, True, False, True],
        "anomaly_score": [1.0, 1.0, 0.99, 1.0], "period": ["2026-01-01"] * 4,
    })
    assert rs.rank_flags(flags)["record_id"].tolist() == ["b", "c", "a", "d"]


# ------------------------------------------------------------------ the 20-row test
def test_twenty_row_test(official, explained):
    """20 flags checked as a clerk would read them: the top 20 by money and a varied 20 for the friend test."""
    top20 = official.head(20)
    friend20 = rs.friend_test_sample(explained, n=20)
    assert len(top20) == 20 and len(friend20) == 20
    assert set(friend20["reason_code"]) == set(explained["reason_code"])          # every kind of flag is shown
    for table in (top20, friend20):
        for text in table["reason_text"]:
            assert rs.sentence_problems(text) == [], text
            assert len(text.split()) <= 32
            assert not re.search(r"\bnan\b|None|\{|\}", text)
    assert top20["money_at_risk"].is_monotonic_decreasing and top20["money_at_risk"].gt(0).all()


def test_explanations_ignore_label_columns():
    pay = load_sheet("payroll_monthly_features")
    noisy = pay.assign(anomaly_type=np.where(np.arange(len(pay)) % 2, "X", "Y"))
    pd.testing.assert_frame_equal(rs.explain_payroll(pay), rs.explain_payroll(noisy))
