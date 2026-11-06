"""Tests for CX-15: the pay-band recommender. No vault needed: gender is only used in the notebook, to measure gaps.
Here we check by construction that the recommendation cannot depend on it."""
import json

import numpy as np
import pandas as pd
import pytest

from cortexhr import pay
from cortexhr.paths import REPORTS_DIR, ROOT


@pytest.fixture(scope="module")
def d():
    return pay.load_salary()


@pytest.fixture(scope="module")
def rec(d):
    return pay.PayBandRecommender().fit(d)


@pytest.fixture(scope="module")
def shipped_oof(d):
    return pay.cv_predictions(lambda: pay.LinearPay(neutralise=["career_gap_months"]), d)


# ------------------------------------------------------------------ the target and the inputs
def test_target_is_the_offer_in_2026_rupees(d):
    assert np.allclose(d["offer_2026"], d["offered_annual_fixed"] / d["market_index"])
    inside = (d["offer_2026"] >= d["band_min_2026"]) & (d["offer_2026"] <= d["band_max_2026"])
    raw_inside = (d["offered_annual_fixed"] >= d["band_min_2026"]) & (d["offered_annual_fixed"] <= d["band_max_2026"])
    assert inside.mean() > 0.99 and raw_inside.mean() < 0.55          # the market index is what makes offers comparable


def test_excluded_columns_are_never_inputs(rec):
    assert not set(pay.FEATURES) & set(pay.EXCLUDED)
    used = {n.split("__")[-1] for n in rec.model_.pipe_.named_steps["prep"].get_feature_names_out()}
    assert used == {"log_band_mid", "prior_experience_years", "career_gap_months", *(f"job_level_{k}" for k in range(2, 6))}
    assert set(rec.params_["estimated_penalties_removed"]) == {"career_gap_months"}     # fitted, then switched off


def test_same_job_inputs_give_the_same_band_whoever_asks(d, rec):
    """Gender, career gap, location and education cannot change the answer: they are not inputs to predict()."""
    rows = d.sample(200, random_state=0)
    other = rows.assign(career_gap_months=rows["career_gap_months"] + 24, gender="Female", work_location="Remote",
                        highest_education="Diploma", skills_count=0)
    assert np.allclose(rec.model_.predict(rows), rec.model_.predict(other))
    with pytest.raises(TypeError):
        rec.recommend("R002", 4, gender="Female")                       # there is nowhere to pass it


def test_the_penalty_is_neutralised_not_copied(d):
    shipped = pay.LinearPay(neutralise=["career_gap_months"]).fit(d)
    copies = pay.LinearPay(extra=["career_gap_months"]).fit(d)
    assert shipped.coefficients()["career_gap_months"] < -0.001          # history: about -0.15% per month
    row = d.head(1).assign(career_gap_months=24)
    assert copies.predict(row)[0] < 0.97 * copies.predict(row.assign(career_gap_months=0))[0]
    assert shipped.predict(row)[0] == shipped.predict(row.assign(career_gap_months=0))[0]
    assert np.all(shipped.penalty_removed(d) >= d["offer_2026"] - 1e-6)  # taking a penalty out never lowers an offer


# ------------------------------------------------------------------ accuracy
def test_linear_beats_the_average_by_role_baseline(d, shipped_oof):
    fold = pay.fold_ids(d)
    y = d["offer_2026"].to_numpy(float)
    base = pay.cv_predictions(pay.RoleAverage, d)
    mae = lambda p, k: np.mean(np.abs(y[fold == k] - p[fold == k]))
    assert all(mae(shipped_oof, k) < mae(base, k) for k in range(1, 6))
    m_ship, m_base = pay.metrics(d, shipped_oof), pay.metrics(d, base)
    assert m_ship["MAE (Rs)"] < m_base["MAE (Rs)"] - 1500 and m_ship["R2"] > m_base["R2"]
    assert 0 < m_ship["R2 inside a role"] < 0.10                       # honest: most of a person's offer is not explained


def test_raw_rupee_baseline_is_far_worse(d):
    raw = pay.metrics(d, pay.cv_predictions(lambda: pay.RoleAverage(raw=True), d))["MAE (Rs)"]
    assert raw > 2.5 * pay.metrics(d, pay.cv_predictions(pay.RoleAverage, d))["MAE (Rs)"]


# ------------------------------------------------------------------ the band
def test_band_is_a_range_inside_the_role_band(rec):
    for role, r in rec.roles_.iterrows():
        for years in [0, 3, 10, 25, 45]:
            out = rec.recommend(role, years)
            assert r["band_min_2026"] - 2500 <= out["low"] <= out["mid"] <= out["high"] <= r["band_max_2026"] + 2500
            assert out["low"] < out["high"]                                # a range, not one number
            assert out["low"] % 5000 == out["mid"] % 5000 == out["high"] % 5000 == 0
            assert out["model_version"] == pay.MODEL_VERSION and "final decision" in out["note"]


def test_band_covers_about_80_percent_of_comparable_offers(d, rec, shipped_oof):
    b = pay.bands(shipped_oof, d["band_min_2026"], d["band_max_2026"], rec.q_low, rec.q_high)
    target = rec.model_.penalty_removed(d)
    inside = ((target >= b["low"]) & (target <= b["high"])).mean()
    assert 0.78 <= inside <= 0.82 and 0.85 < rec.q_low < 0.95 < 1.05 < rec.q_high < 1.15


def test_more_experience_never_lowers_the_band(rec):
    mids = [rec.recommend("R007", y)["mid"] for y in range(0, 40, 5)]
    assert mids == sorted(mids)


def test_market_index_scales_a_later_offer(rec):
    now, later = rec.recommend("R002", 4), rec.recommend("R002", 4, market_index=1.055)
    assert later["mid"] == pytest.approx(now["mid"] * 1.055, abs=5000)


def test_bad_requests_raise_clear_errors(rec):
    with pytest.raises(KeyError, match="unknown role"):
        rec.recommend("R999", 4)
    for years in [-1, 46]:
        with pytest.raises(ValueError, match="between 0 and 45"):
            rec.recommend("R002", years)


# ------------------------------------------------------------------ the saved model and the evidence
def test_formula_and_json_give_the_sklearn_answer(d, rec, tmp_path):
    rows = d.sample(50, random_state=1)
    formula = [rec.predict_mid(r.role_id, r.job_level, r.prior_experience_years) for r in rows.itertuples()]
    assert np.allclose(formula, rec.model_.predict(rows))
    pay.save_recommender(rec, tmp_path)
    again = pay.load_recommender(tmp_path)
    assert all(again.recommend(r, y) == rec.recommend(r, y) for r in ["R002", "R007", "R051"] for y in [0, 8])


def test_saved_model_file_is_the_current_fit(rec):
    saved = json.loads((ROOT / "models" / pay.MODEL_FILE).read_text(encoding="utf-8"))
    assert saved["model_version"] == pay.MODEL_VERSION and saved["features"] == pay.FEATURES and "in use" in saved["status"]
    assert saved["trained_on"]["rows"] == 2934 and saved["evaluation"] == rec.evaluation_
    assert saved["band_quantiles"]["low"] == pytest.approx(rec.q_low, abs=1e-6)
    assert saved["params"]["prior_experience_years"] == pytest.approx(rec.params_["prior_experience_years"], abs=1e-6)
    assert "gender" not in json.dumps(saved["params"]) and len(saved["roles"]) == 47


def test_predictions_were_frozen_before_the_vault(shipped_oof):
    frozen = pd.read_csv(REPORTS_DIR / "cx15_predictions_before_vault.csv")
    assert list(frozen.columns) == ["hire_id", "fold", "baseline", "linear", "boosting", "copies_history", "shipped"]
    assert len(frozen) == 2934 and np.allclose(frozen["shipped"], shipped_oof, atol=1)
