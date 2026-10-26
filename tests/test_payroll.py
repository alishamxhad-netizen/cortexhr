"""Tests for the CX-06 payroll detector. They never need the vault (labels are not in Git)."""
import numpy as np
import pandas as pd
import pytest

from cortexhr import payroll as pr
from cortexhr.paths import load_sheet
from cortexhr_helpers import catch_rate


@pytest.fixture(scope="module")
def pay():
    return load_sheet("payroll_monthly_features")


@pytest.fixture(scope="module")
def results(pay):
    return pr.detect(pay)


def payslip(**kw):
    """A correct payslip: 30-day month, Rs 52,000 fixed, 2 overtime hours, PF Rs 1,800, PT Rs 200."""
    fixed, hours = 52000.0, 2.0
    ot = 2 * fixed / 208 * hours                                   # = 1,000
    base = dict(payroll_item_id="PI-X", run_id="PR-2026-06", employee_id="EMP-X", month="2026-06-01",
                department_id="D01", role_id="R001", job_level=1, overtime_eligible="Y",
                monthly_fixed_gross=fixed, payable_days=30.0, lop_days=0.0, overtime_hours_paid=hours,
                overtime_pay=ot, variable_pay=0.0, variable_pay_type=None, gross_pay=fixed + ot,
                pf_employee=1800.0, esi_employee=0.0, professional_tax=200, tds=0.0, other_deductions=0,
                total_deductions=2000.0, net_pay=fixed + ot - 2000.0)
    base.update(kw)
    return base


def history(n=4, **last):
    """n correct months for one employee, the last one changed by **last."""
    months = [f"2026-0{m}-01" for m in range(3, 3 + n)]
    rows = [payslip(payroll_item_id=f"PI-{i}", month=m) for i, m in enumerate(months)]
    rows[-1].update(last)
    return pd.DataFrame(rows)


def rules_for(df):
    return pr.payroll_rules(pr.payroll_features(df)).iloc[-1]


def test_correct_payslip_adds_up_and_breaks_no_rule():
    df = history()
    f = pr.payroll_features(df).iloc[-1]
    assert f["gross_miss"] == 0 and f["net_miss"] == 0 and f["ot_pay_miss"] == pytest.approx(0, abs=1e-12)
    assert f["pf_drop"] == 0 and f["fixed_vs_own"] == 1 and f["gross_vs_earned"] == pytest.approx(1 + 1000 / 52000)
    assert not rules_for(df).any()


def test_part_month_is_not_odd():
    """A joiner paid for 10 of 30 days: gross, PF and ratios are pro-rated, so no rule fires."""
    earned = 52000 * 10 / 30
    pf = 0.048 * earned
    df = history(payable_days=10.0, overtime_hours_paid=0.0, overtime_pay=0.0, gross_pay=earned,
                 pf_employee=pf, professional_tax=0, total_deductions=pf, net_pay=earned - pf)
    f = pr.payroll_features(df).iloc[-1]
    assert f["gross_vs_earned"] == pytest.approx(1) and f["pf_drop"] == pytest.approx(0, abs=1e-9)
    assert not rules_for(df).any()


@pytest.mark.parametrize("change, rule", [
    (dict(tds=60000.0, total_deductions=62000.0, net_pay=53000 - 62000.0), "NEGATIVE_NET_PAY"),
    (dict(gross_pay=530000.0, net_pay=528000.0), "GROSS_ABOVE_NORM"),                      # decimal shifted
    (dict(gross_pay=53000 * 0.88, net_pay=53000 * 0.88 - 2000), "GROSS_BELOW_EXPECTED"),  # 12% short
    (dict(overtime_hours_paid=60.0, overtime_pay=30000.0, gross_pay=82000.0, net_pay=80000.0), "OVERTIME_ABOVE_CAP"),
    (dict(overtime_pay=8000.0, gross_pay=60000.0, net_pay=58000.0), "OVERTIME_PAY_MISMATCH"),
    (dict(pf_employee=0.0, total_deductions=200.0, net_pay=52800.0), "PF_NOT_DEDUCTED"),
    (dict(net_pay=45000.0), "TOTALS_DO_NOT_ADD_UP"),
])
def test_each_rule_fires(change, rule):
    assert rules_for(history(**change))[rule]


def test_zero_pay_is_reported_as_zero_pay():
    df = history(gross_pay=0.0, total_deductions=0.0, net_pay=0.0)
    r = pr.detect(df, contamination=0.2)
    assert r.iloc[-1]["ZERO_PAY"] and r.iloc[-1]["reason_code"] == "ZERO_PAY"


def test_fixed_pay_jump_is_the_reason_not_its_symptoms():
    """Fixed pay 3x the usual: the root cause is reported before the totals it breaks."""
    df = history(n=5, monthly_fixed_gross=156000.0, gross_pay=157000.0, net_pay=150000.0)
    r = pr.detect(df, contamination=0.2).iloc[-1]
    assert r["FIXED_PAY_JUMP"] and r["reason_code"] == "FIXED_PAY_JUMP"


def test_only_the_later_copy_is_a_duplicate():
    df = history()
    df = pd.concat([df, df.iloc[[-1]].assign(payroll_item_id="PI-COPY")], ignore_index=True)
    rules = pr.payroll_rules(pr.payroll_features(df))
    assert rules["DUPLICATE_PAYMENT"].tolist() == [False, False, False, False, True]


def test_people_who_never_pay_pf_are_not_flagged():
    df = history(n=4)
    df[["pf_employee", "total_deductions"]] = [0.0, 200.0]
    df["net_pay"] = df["gross_pay"] - 200.0
    assert not rules_for(df)["PF_NOT_DEDUCTED"]


def test_real_payslips_add_up_except_a_few(pay):
    """The pay identities hold on almost every real row, which is why re-calculation rules work."""
    f = pr.payroll_features(pay)
    assert (f["gross_miss"] < 0.001).mean() > 0.99 and (f["net_miss"] < 0.001).mean() > 0.99


def test_model_flags_the_review_budget(pay, results):
    assert results["model_flag"].sum() == pytest.approx(pr.BASELINE_CONTAMINATION * len(pay), abs=2)
    assert (results["flagged"] == (results["model_flag"] | results["rule_flag"])).all()


def test_every_flag_has_a_reason(results):
    flagged = results[results["flagged"]]
    assert flagged["reason_code"].isin(pr.REASONS).all() and flagged["reason_text"].notna().all()
    assert results.loc[~results["flagged"], "reason_code"].isna().all()
    model_only = results["model_flag"] & ~results["rule_flag"]
    assert (results.loc[model_only, "reason_code"] == "STATISTICAL_OUTLIER").all()


def test_detector_ignores_label_columns(pay):
    """Adding label columns to the input must change nothing: the detector cannot use them."""
    noisy = pay.assign(anomaly_type=np.where(np.arange(len(pay)) % 2, "X", "Y"), is_error=1)
    pd.testing.assert_frame_equal(pr.detect(pay), pr.detect(noisy))


def test_duplicates_are_found_by_employee_and_month_not_by_id(pay):
    """Renaming every payslip id must not change which rows are duplicates."""
    renamed = pay.assign(payroll_item_id=[f"PI-{i:06d}" for i in range(len(pay))])
    a = pr.payroll_rules(pr.payroll_features(pay))["DUPLICATE_PAYMENT"]
    b = pr.payroll_rules(pr.payroll_features(renamed))["DUPLICATE_PAYMENT"]
    assert a.sum() > 0 and a.equals(b)


def test_sample_format_matches_kit_sheet(results):
    out = pr.to_sample_format(results, scored_at="2026-10-26 09:00:00")
    assert list(out.columns) == list(load_sheet("sample_anomaly_results").columns)
    assert out["anomaly_score"].between(0, 1).all() and len(out) == results["flagged"].sum()


def test_measure_against_labels_per_type():
    labels = pd.DataFrame({"payroll_item_id": ["a", "b", "c", "d"], "anomaly_type": ["T1", "T1", "T2", "T2"]})
    overall, per_type = pr.measure_against_labels(["a", "c", "z"], labels, catch_rate)
    assert overall["caught"] == 2 and overall["precision"] == pytest.approx(2 / 3)
    assert per_type.loc["T1", "recall"] == 0.5


def test_precision_by_reason():
    results = pd.DataFrame({"payroll_item_id": ["a", "b", "c", "z"], "flagged": True,
                            "reason_code": ["ZERO_PAY", "ZERO_PAY", "STATISTICAL_OUTLIER", "STATISTICAL_OUTLIER"]})
    labels = pd.DataFrame({"payroll_item_id": ["a", "b", "c"], "anomaly_type": ["ZP", "ZP", "OT"]})
    t = pr.precision_by_reason(results, labels).set_index("reason_code")
    assert t.loc["ZERO_PAY", "precision"] == 1 and t.loc["ZERO_PAY", "matches_type"] == "ZP"
    assert t.loc["STATISTICAL_OUTLIER", "precision"] == 0.5
