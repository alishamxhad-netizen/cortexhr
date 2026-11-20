"""Tests for CX-13: attrition model v2 (LightGBM), same-fold comparison, nested tuning, calibration, versions."""
import json

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("lightgbm")

from sklearn.compose import ColumnTransformer
from sklearn.metrics import brier_score_loss
from sklearn.model_selection import cross_val_predict
from sklearn.pipeline import Pipeline

from cortexhr import attrition as at
from cortexhr import evaluation as ev
from cortexhr import risk
from cortexhr.features import FORBIDDEN_COLUMNS, build_pipeline, load_training_data
from cortexhr.paths import DATA_DIR, REPORTS_DIR, load_sheet


@pytest.fixture(scope="module")
def data():
    return load_training_data()


@pytest.fixture(scope="module")
def folds(data):
    return at.fold_data(*data)


@pytest.fixture(scope="module")
def info():
    return json.loads((at.MODELS_DIR / "models_info.json").read_text())


@pytest.fixture(scope="module")
def v2_settings(info):
    return {k: info["attrition_v2"]["params"][k] for k in at.GRID}


# ------------------------------------------------------------------ the same folds, the same pipeline
def test_the_folds_are_the_cx03_folds(data):
    cx03 = pd.read_csv(REPORTS_DIR / "cx03_oof_predictions.csv")
    assert (ev.fold_ids(*data) == cx03["fold"].to_numpy()).all()


def test_cached_fold_tables_reproduce_cx03(folds):
    """fold_data() = the CX-02 pipeline fitted on each training part: the CX-03 logistic score comes out exactly."""
    cx03 = pd.read_csv(REPORTS_DIR / "cx03_cv_results.csv").set_index("model")
    lr = at.fold_scores(at.baseline_logistic, folds)
    assert round(lr["roc_auc_mean"], 4) == cx03.loc["Logistic Regression (balanced)", "roc_auc_mean"]
    for f in folds:
        assert len(set(f.val_index)) == len(f.y_val) and list(f.X_train.columns) == list(f.X_val.columns)


# ------------------------------------------------------------------ tuning
def test_nested_cv_chooses_on_the_inner_folds_only(data):
    configs = [dict(num_leaves=2, n_estimators=50, min_child_samples=30, reg_lambda=0.0),
               dict(num_leaves=8, n_estimators=50, min_child_samples=30, reg_lambda=0.0)]
    res = at.nested_cv(*data, configs, inner_splits=2, n_jobs=1)
    log = res["log"]
    for _, row in res["chosen"].iterrows():
        fold = log[log["outer_fold"] == row["outer_fold"]]
        assert row["config"] == fold.loc[fold["inner_auc"].idxmax(), "config"]          # picked by the inner score
        assert row["outer_auc"] == pytest.approx(fold.loc[fold["config"] == row["config"], "outer_auc"].iloc[0])
    assert res["roc_auc_mean"] == pytest.approx(res["chosen"]["outer_auc"].mean())


def test_choose_final_prefers_the_simpler_model_on_a_tie():
    table = pd.DataFrame([dict(num_leaves=8, n_estimators=300, min_child_samples=30, reg_lambda=0.0, auc=0.72),
                          dict(num_leaves=3, n_estimators=800, min_child_samples=30, reg_lambda=0.0, auc=0.72),
                          dict(num_leaves=3, n_estimators=300, min_child_samples=80, reg_lambda=10.0, auc=0.72),
                          dict(num_leaves=4, n_estimators=150, min_child_samples=30, reg_lambda=0.0, auc=0.71)])
    assert at.choose_final(table, "auc") == dict(num_leaves=3, n_estimators=300, min_child_samples=80, reg_lambda=10.0)


def test_grid_has_48_settings():
    configs = at.grid_configs()
    assert len(configs) == 48 and len({tuple(c.items()) for c in configs}) == 48


# ------------------------------------------------------------------ honest scores
def test_v2_scores_honestly_and_does_not_memorise(folds, v2_settings):
    v2 = at.fold_scores(lambda: at.lgbm(v2_settings), folds)
    assert 0.70 <= v2["roc_auc_mean"] <= 0.75 and ev.leakage_alarm(v2["roc_auc_mean"]) == "ok"
    assert v2["train_roc_auc_mean"] < 0.90


def test_lightgbm_defaults_memorise(folds, v2_settings):
    default = at.fold_scores(lambda: at.lgbm(None), folds)
    assert default["train_roc_auc_mean"] > 0.99
    assert default["roc_auc_mean"] < at.fold_scores(lambda: at.lgbm(v2_settings), folds)["roc_auc_mean"]


def test_the_leakage_alarm_catches_a_leaky_lightgbm(data, v2_settings):
    X, y = data
    X_leaky = X.assign(exit_amount_leak=X["fnf_settlement_amount"].fillna(0))
    leaky = Pipeline([("features", ColumnTransformer([("clean", build_pipeline(), slice(None)),
                                                      ("leak", "passthrough", ["exit_amount_leak"])], verbose_feature_names_out=False)),
                      ("model", at.lgbm(v2_settings))])
    assert ev.leakage_alarm(ev.cross_validated_scores(leaky, X_leaky, y)["roc_auc_mean"]).startswith("ALARM")


def test_corrected_t_test_matches_the_formula():
    d = np.array([0.01, 0.02, 0.03, 0.0, 0.04])
    out = at.corrected_paired_t(d, test_share=0.2)
    t = d.mean() / np.sqrt(d.var(ddof=1) * (1 / 5 + 0.2 / 0.8))
    assert out["t"] == pytest.approx(round(t, 2)) and out["folds_won"] == 4
    plain_t = d.mean() / np.sqrt(d.var(ddof=1) / 5)
    assert abs(t) < abs(plain_t)                     # the correction makes cross-validation look less certain


# ------------------------------------------------------------------ calibration
def test_v2_probabilities_are_calibrated(data, v2_settings):
    X, y = data
    p = cross_val_predict(at.v2_pipeline(v2_settings), X, y, cv=ev.make_cv(), method="predict_proba")[:, 1]
    assert abs(p.mean() - y.mean()) < 0.015
    assert brier_score_loss(y, p) < brier_score_loss(y, np.full(len(y), y.mean()))
    top = risk.calibration_table(y, p).iloc[-1]
    assert abs(top["mean_score"] - top["observed_leave_rate"]) < 0.05


# ------------------------------------------------------------------ saved with a version
def test_models_info_lists_both_versions(info, v2_settings):
    md5 = at._md5(DATA_DIR / "attrition_dataset.csv")
    for key, version in [("attrition_v1", "attrition-v1"), ("attrition_v2", "attrition-v2")]:
        entry = info[key]
        assert entry["model_version"] == version and entry["trained_on"]["csv_md5"] == md5
        assert (at.MODELS_DIR / entry["file"]).exists() and entry["evaluation"]
    assert info["attrition_v2"]["params"] == {**at.FIXED_PARAMS, **v2_settings}
    assert "in use" in info["attrition_v2"]["status"] and "baseline" in info["attrition_v1"]["status"]
    assert all(info[k]["status"] == at.VERSIONS[v]["status"] for k, v in [("attrition_v1", "attrition-v1"), ("attrition_v2", "attrition-v2")])


@pytest.mark.parametrize("version", ["attrition-v1", "attrition-v2", "attrition-v3"])
def test_saved_versions_load_score_and_match_a_rebuild(version, data):
    X, y = data
    bundle = at.load_attrition(version)
    assert bundle["model_version"] == version
    assert not any(c in name for name in bundle["features"] for c in FORBIDDEN_COLUMNS)
    scoring = load_sheet("attrition_scoring_2026")
    p = at.predict_proba(bundle, scoring)
    assert len(p) == len(scoring) and ((p > 0) & (p < 1)).all()
    assert abs(at.predict_proba(bundle, X).mean() - y.mean()) < 0.02
    if not bundle.get("rebuilt_on_load"):          # same library versions: the file equals a fresh build
        params = None if version == "attrition-v1" else {k: bundle["params"][k] for k in at.GRID}
        fresh = at.build_bundle(version, params, X, y)
        assert np.allclose(at.predict_proba(fresh, scoring), p, atol=1e-4)
