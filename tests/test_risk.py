"""Tests for CX-04 (cortexhr.risk + the kit's risk_bands / binary_report). Run from the repo root:  pytest -q"""
import numpy as np
import pandas as pd
import pytest

from cortexhr import evaluation as ev
from cortexhr import risk
from cortexhr.features import load_training_data
from cortexhr_helpers import binary_report, risk_bands


@pytest.fixture
def toy():
    rng = np.random.default_rng(0)
    p = rng.random(1000)
    y = (rng.random(1000) < p * 0.3).astype(int)          # higher score -> more leavers
    return y, p


def test_risk_bands_split_10_20_70(toy):
    _, p = toy
    counts = pd.Series(risk_bands(p)).value_counts()
    assert counts["High"] == 100 and counts["Medium"] == 200 and counts["Low"] == 700


def test_band_summary_adds_up(toy):
    y, p = toy
    table = risk.band_summary(y, p, risk_bands(p)).set_index("band")
    parts = table.loc[["High", "Medium", "Low"]]
    assert parts["employees"].sum() == table.loc["Total", "employees"] == len(y)
    assert parts["real_leavers"].sum() == y.sum()
    assert parts["share_of_all_leavers"].sum() == pytest.approx(1.0)
    assert table.loc["High", "leave_rate"] > table.loc["Low", "leave_rate"]


def test_lift_perfect_and_random():
    y = np.array([1] * 10 + [0] * 90)
    perfect = risk.lift_table(y, np.linspace(1, 0, 100))
    assert perfect.loc[0, "real_leavers"] == 10 and perfect.loc[0, "lift"] == pytest.approx(10.0)
    assert perfect["cumulative_share_of_leavers"].iloc[-1] == pytest.approx(1.0)
    flat = risk.lift_table(y, np.zeros(100))               # no information: lift is only what row order gives
    assert flat["real_leavers"].sum() == 10


def test_calibration_table_on_calibrated_scores():
    rng = np.random.default_rng(1)
    p = rng.random(200_000)
    y = (rng.random(200_000) < p).astype(int)              # perfectly calibrated by construction
    table = risk.calibration_table(y, p)
    assert (table["gap"].abs() < 0.01).all()


def test_calibration_summary_flags_inflated_scores():
    y = np.array([1] * 15 + [0] * 85)
    inflated = risk.calibration_summary(y, np.full(100, 0.4))
    assert inflated["mean_score"] > inflated["real_leave_rate"]
    assert inflated["brier_score"] > inflated["brier_if_everyone_gets_base_rate"]


def test_per_fold_report_has_mean_and_sd(toy):
    y, p = toy
    folds = np.arange(len(y)) % 5
    table = risk.per_fold_report(binary_report, y, p, folds)
    assert list(table.index) == ["mean", "std"] and "pr_auc" in table.columns


def test_mismatched_lengths_raise():
    with pytest.raises(ValueError):
        risk.band_summary([0, 1], [0.1], ["Low", "High"])


def test_calibrated_model_gives_honest_probabilities():
    """Out-of-fold, the calibrated model's average probability should match the real leave rate."""
    X, y = load_training_data()
    p = ev.out_of_fold_proba(ev.calibrated_logistic(), X, y)
    summary = risk.calibration_summary(y, p)
    assert summary["mean_score"] == pytest.approx(summary["real_leave_rate"], abs=0.02)
    assert summary["brier_score"] < summary["brier_if_everyone_gets_base_rate"]
