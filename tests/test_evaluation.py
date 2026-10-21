"""Tests for CX-03 baselines (cortexhr.evaluation). Run from the repo root:  pytest -q"""
import numpy as np
import pandas as pd
import pytest

from cortexhr import evaluation as ev
from cortexhr.features import load_training_data
from cortexhr.paths import load_sheet


@pytest.fixture(scope="module")
def data():
    return load_training_data()


def test_folds_are_fixed(data):
    X, y = data
    np.testing.assert_array_equal(ev.fold_ids(X, y), ev.fold_ids(X, y, ev.make_cv()))
    assert sorted(set(ev.fold_ids(X, y))) == [1, 2, 3, 4, 5]


def test_folds_are_stratified(data):
    X, y = data
    folds = ev.fold_table(X, y)
    assert (folds["leaver_share"] - y.mean()).abs().max() < 0.01
    assert folds["validation_rows"].sum() == len(X)          # every row validated exactly once


def test_dummy_matches_benchmark(data):
    X, y = data
    s = ev.cross_validated_scores(ev.baseline_models()["Dummy (always stays)"], X, y)
    assert s["roc_auc_mean"] == pytest.approx(0.5)
    assert s["recall_mean"] == 0
    assert s["accuracy_mean"] == pytest.approx(1 - y.mean(), abs=0.002)   # 'right' 85% of the time
    assert s["pr_auc_mean"] == pytest.approx(y.mean(), abs=0.002)


def test_logistic_regression_is_honest(data):
    """Tripwire: if a leak sneaks into the pipeline this score jumps far above the benchmark (0.713)."""
    X, y = data
    s = ev.cross_validated_scores(ev.baseline_models()["Logistic Regression (balanced)"], X, y)
    assert 0.68 <= s["roc_auc_mean"] <= 0.74
    assert ev.leakage_alarm(s["roc_auc_mean"]) == "ok"


def test_leaky_model_trips_the_alarm(data):
    X, y = data
    X_leaky = X.assign(exit_amount_leak=X["fnf_settlement_amount"].fillna(0))
    s = ev.cross_validated_scores(ev.leaky_logistic(), X_leaky, y)
    assert s["roc_auc_mean"] > 0.99
    assert ev.leakage_alarm(s["roc_auc_mean"]).startswith("ALARM")


@pytest.mark.parametrize("auc, verdict", [(0.5, "ok"), (0.71, "ok"), (0.90, "ok"), (0.91, "ALARM"), (1.0, "ALARM")])
def test_leakage_alarm_threshold(auc, verdict):
    assert ev.leakage_alarm(auc).startswith(verdict)


def test_out_of_fold_probabilities_cover_every_row(data):
    X, y = data
    p = ev.out_of_fold_proba(ev.baseline_models()["Logistic Regression (balanced)"], X, y)
    assert len(p) == len(X)
    assert ((p >= 0) & (p <= 1)).all()


def test_unlimited_tree_overfits(data):
    X, y = data
    s = ev.cross_validated_scores(ev.baseline_models()["Decision Tree (no depth limit)"], X, y)
    assert s["train_roc_auc_mean"] > 0.99 and s["roc_auc_mean"] < 0.65


def test_compare_with_benchmark_table():
    bench = load_sheet("baseline_benchmarks")
    mine = pd.DataFrame([{"model": "LR", **{f"{m}_mean": 0.5 for m in ev.METRICS},
                          **{f"{m}_sd": 0.01 for m in ev.METRICS}}])
    table = ev.compare_with_benchmark(mine, bench, {"LR": "Logistic Regression (class_weight=balanced)"})
    assert table.loc[0, "bench_roc_auc"] == pytest.approx(0.713)
    assert table.loc[0, "gap"] == pytest.approx(0.5 - 0.713, abs=0.001)
