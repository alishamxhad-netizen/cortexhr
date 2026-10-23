"""Tests for the CX-05 attendance detector. They never need the vault (labels are not in Git)."""
import numpy as np
import pandas as pd
import pytest

from cortexhr import anomaly as an
from cortexhr.paths import load_sheet
from cortexhr_helpers import catch_rate


@pytest.fixture(scope="module")
def att():
    return load_sheet("attendance_monthly_features")


@pytest.fixture(scope="module")
def results(att):
    return an.detect(att)


def row(**kw):
    base = dict(attendance_feature_id="AF-X", employee_id="EMP-X", month="2026-01-01", scheduled_days=20,
                present_days=20, wfh_days=5, half_days_unpaid=0, paid_leave_days=0, unpaid_absence_days=0,
                longest_unpaid_streak_days=0, late_arrivals=1, avg_hours_worked=8.7, overtime_hours=0.0,
                attendance_rate=1.0)
    base.update(kw)
    return base


def rules_for(**kw):
    df = pd.DataFrame([row(**kw)])
    return an.attendance_rules(an.attendance_features(df)).iloc[0]


def test_normal_month_breaks_no_rule():
    assert not rules_for().any()


@pytest.mark.parametrize("change, rule", [
    (dict(present_days=0, unpaid_absence_days=20, longest_unpaid_streak_days=20, avg_hours_worked=0.0), "NO_ATTENDANCE"),
    (dict(avg_hours_worked=18.9), "IMPOSSIBLE_HOURS"),
    (dict(present_days=12, unpaid_absence_days=8, longest_unpaid_streak_days=8), "LONG_UNPAID_ABSENCE"),
    (dict(late_arrivals=13), "FREQUENT_LATE"),
])
def test_each_rule_fires(change, rule):
    assert rules_for(**change)[rule]


def test_month_of_paid_leave_is_not_an_anomaly():
    """Maternity-style month: no presence, fully covered by approved paid leave."""
    r = rules_for(present_days=0, paid_leave_days=20, avg_hours_worked=0.0, attendance_rate=0.0)
    assert not r.any()


def test_leave_month_hours_are_per_day_present():
    """avg_hours_worked counts paid-leave days as 0 hours; the feature undoes that."""
    f = an.attendance_features(pd.DataFrame([row(present_days=10, paid_leave_days=10, avg_hours_worked=4.4)]))
    assert f.loc[0, "hours_per_present_day"] == pytest.approx(8.8)


def test_real_hours_per_present_day_are_tight(att):
    h = an.attendance_features(att)["hours_per_present_day"]
    assert 8.5 < h.median() < 9.0 and h.quantile(0.99) < 10.5


def test_model_flags_about_three_percent(att, results):
    assert results["model_flag"].sum() == pytest.approx(0.03 * len(att), abs=2)
    assert (results["flagged"] == (results["model_flag"] | results["rule_flag"])).all()


def test_every_flag_has_a_reason(results):
    flagged = results[results["flagged"]]
    assert flagged["reason_code"].isin(an.REASONS).all()
    assert flagged["reason_text"].notna().all()
    assert results.loc[~results["flagged"], "reason_code"].isna().all()


def test_full_paid_leave_months_are_not_flagged(att, results):
    leave = (att["present_days"] == 0) & (att["paid_leave_days"] >= att["scheduled_days"] - 1)
    assert leave.sum() > 0 and not results.loc[leave, "flagged"].any()


def test_detector_ignores_label_columns(att):
    """Adding a label column to the input must change nothing: the detector cannot use it."""
    noisy = att.assign(anomaly_type=np.where(np.arange(len(att)) % 2, "X", "Y"))
    pd.testing.assert_frame_equal(an.detect(att), an.detect(noisy))


def test_review_queue_ranks_rules_first_and_caps_per_month(results):
    q = an.review_queue(results, per_month=5)
    assert q.groupby("month").size().max() <= 5
    for _, month in q.groupby("month"):
        assert month["priority"].is_monotonic_decreasing


def test_sample_format_matches_kit_sheet(results):
    out = an.to_sample_format(results, scored_at="2026-10-23 09:00:00")
    assert list(out.columns) == list(load_sheet("sample_anomaly_results").columns)
    assert (out["anomaly_score"].between(0, 1)).all() and len(out) == results["flagged"].sum()


def test_measure_against_labels_per_type():
    labels = pd.DataFrame({"attendance_feature_id": ["a", "b", "c", "d"], "anomaly_type": ["T1", "T1", "T2", "T2"]})
    overall, per_type = an.measure_against_labels(["a", "c", "z"], labels, catch_rate)
    assert overall["caught"] == 2 and overall["precision"] == pytest.approx(2 / 3)
    assert per_type.loc["T1", "recall"] == 0.5
