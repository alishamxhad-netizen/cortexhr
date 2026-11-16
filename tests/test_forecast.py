"""Tests for CX-16: the headcount and exits forecast, its events, its backtest and its output format."""
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("statsmodels")

from cortexhr import forecast as fc
from cortexhr.paths import REPORTS_DIR, load_sheet


@pytest.fixture(scope="module")
def history():
    return fc.load_history()


@pytest.fixture(scope="module")
def forecast(history):
    rows, paths, models, factor = fc.forecast_all(history)
    return fc.to_sample_format(rows, models["ALL"].trained_through), paths, models, factor


# ------------------------------------------------------------------ the data and the events
def test_history_adds_up(history):
    company = fc.series(history, "ALL")
    assert (company["headcount_start"] + company["hires"] - company["exits"] == company["headcount_end"]).all()
    depts = history[history["department_id"] != "ALL"].groupby("month")["headcount_end"].sum()
    assert (depts.to_numpy() == company["headcount_end"].to_numpy()).all()
    assert len(company) == 81 and company.index[-1] == pd.Timestamp("2026-09-01")


def test_event_terms_match_the_data(history):
    for dept in ["ALL", *fc.DEPARTMENTS]:
        s = fc.series(history, dept)
        terms = fc.event_terms(s.index, dept)
        assert (terms["drive"].to_numpy() == s["hiring_drive_flag"].to_numpy()).all(), dept
    terms = fc.event_terms(fc.series(history).index, "ALL")
    assert list(terms.index[terms["freeze"] == 1].strftime("%Y-%m")) == ["2020-04", "2020-05", "2020-06"]
    pay = list(terms.index[terms["pay_policy"] == 1].strftime("%Y-%m"))
    assert pay == ["2021-04", "2021-05", "2023-07", "2023-08", "2025-04", "2025-05", "2026-04", "2026-05"]   # event month + next


def test_freeze_months_are_left_out_of_the_hiring_fit(history):
    m = fc.fit_flow(history, "ALL")
    assert m.hires.left_out == {"freeze": 3}
    assert np.all(np.abs(m.hires.params) < 5) and np.all(np.isfinite(np.diag(m.hires.cov)))   # no "infinite" effect
    assert "freeze" in m.exits.columns and "drive" not in m.exits.columns and "pay_policy" not in m.hires.columns


def test_recent_months_count_more():
    w = fc.recency_weights(81)
    assert w[-1] == 1 and w[-1 - fc.HALF_LIFE] == pytest.approx(0.5) and np.all(np.diff(w) > 0)
    assert np.all(fc.recency_weights(10, None) == 1)


# ------------------------------------------------------------------ baselines
def test_baseline_is_same_as_last_year_plus_trend(history):
    b = fc.seasonal_baseline(history, "ALL", "2026-03-01")
    y = fc.series(history)["headcount_end"]
    assert b["headcount_end"].iloc[0] == y["2026-03-01"] + y["2025-04-01"] - y["2025-03-01"] == 411
    exits = fc.series(history)["exits"]
    assert b["exits"].iloc[0] == pytest.approx(np.mean([exits["2025-04-01"], exits["2024-04-01"], exits["2023-04-01"]]))


def test_kit_method_reproduces_sample_forecast(history):
    sample = load_sheet("sample_forecast")
    for dept in ["ALL", *fc.DEPARTMENTS]:
        rows = sample[(sample["department_id"] == dept) & (sample["metric"] == "headcount_end")]
        assert np.allclose(fc.kit_sample_method(history, dept).round(1), rows["forecast_value"], atol=0.051), dept


# ------------------------------------------------------------------ the model and its simulation
def test_fit_never_sees_months_after_the_origin(history):
    changed = history.copy()
    later = changed["month"] > pd.Timestamp("2026-03-01")
    changed.loc[later, ["hires", "exits", "headcount_end"]] = 999
    a = fc.simulate(fc.fit_flow(history, "ALL", "2026-03-01"), n=200)[1]["headcount_end"]
    b = fc.simulate(fc.fit_flow(changed, "ALL", "2026-03-01"), n=200)[1]["headcount_end"]
    assert np.array_equal(a, b)


def test_simulated_paths_follow_the_headcount_identity(history):
    model = fc.fit_flow(history, "ALL")
    months, p = fc.simulate(model, n=500)
    expected = model.last_headcount + np.cumsum(p["hires"] - p["exits"], axis=1)
    assert np.array_equal(p["headcount_end"], expected)
    start = np.column_stack([np.full(500, model.last_headcount), p["headcount_end"][:, :-1]])
    assert np.allclose(p["attrition_rate_monthly_pct"], p["exits"] / start * 100)
    assert list(months.strftime("%Y-%m")) == ["2026-10", "2026-11", "2026-12", "2027-01", "2027-02", "2027-03"]


def test_same_seed_same_forecast_and_a_drive_adds_hires(history):
    model = fc.fit_flow(history, "ALL")
    a, b = fc.simulate(model, n=300)[1], fc.simulate(model, n=300)[1]
    assert np.array_equal(a["headcount_end"], b["headcount_end"])
    drive = fc.simulate(model, n=2000, future_events={"drive": ["2027-01-01"]})[1]
    plain = fc.simulate(model, n=2000)[1]
    assert drive["hires"][:, 3].mean() > plain["hires"][:, 3].mean() and np.array_equal(drive["hires"][:, :3], plain["hires"][:, :3])


# ------------------------------------------------------------------ the checklist
def test_output_columns_match_the_sample(forecast):
    out, *_ = forecast
    sample = load_sheet("sample_forecast")
    assert list(out.columns) == list(sample.columns) and len(out) == 84 and out["forecast_id"].is_unique
    pairs = set(zip(sample["metric"], sample["department_id"], sample["forecast_month"]))
    assert pairs <= set(zip(out["metric"], out["department_id"], out["forecast_month"]))       # every sample row has a twin
    assert (out["lower_80"] <= out["forecast_value"]).all() and (out["forecast_value"] <= out["upper_80"]).all()
    assert (out["trained_through"] == "2026-09").all() and (out["model_version"] == fc.MODEL_VERSION).all()


def test_departments_add_up_to_the_company(forecast):
    out, _, _, factor = forecast
    hc = out[out["metric"] == "headcount_end"]
    total = hc[hc["department_id"] != "ALL"].groupby("forecast_month")["forecast_value"].sum() + 1     # + D00
    assert np.allclose(total, hc[hc["department_id"] == "ALL"].set_index("forecast_month")["forecast_value"], atol=0.35)
    assert factor.between(0.98, 1.02).all()


def test_model_beats_both_baselines_on_the_earlier_windows(history):
    bt = fc.backtest(history, pd.date_range("2023-09-01", "2025-09-01", freq="MS"), n=600)
    t = fc.error_table(bt).set_index(["metric", "method"])
    assert t.loc[("headcount_end", "model"), "MAE"] < 0.7 * t.loc[("headcount_end", "baseline"), "MAE"]
    assert t.loc[("headcount_end", "model"), "MAE"] < t.loc[("headcount_end", "kit_sample_method"), "MAE"]
    assert t.loc[("exits", "model"), "MAE"] < t.loc[("exits", "baseline"), "MAE"]
    assert 0.75 <= t.loc[("headcount_end", "model"), "inside 80% range"] <= 0.97                        # a calibrated range


def test_saved_evidence_is_current(history, forecast):
    out, *_ = forecast
    saved = pd.read_csv(REPORTS_DIR / "cx16_forecast_2026-10_to_2027-03.csv")
    assert list(saved.columns) == list(out.columns) and len(saved) == len(out)
    assert np.allclose(saved["forecast_value"], out["forecast_value"], atol=1.5)       # other library versions shift a little
    js = fc.load_forecast()
    assert js["model_version"] == fc.MODEL_VERSION and len(js["rows"]) == 84 and js["half_life_months"] == fc.HALF_LIFE
    assert pd.DataFrame(js["rows"]).equals(saved)
    summary = pd.read_csv(REPORTS_DIR / "cx16_backtest_summary.csv")
    hold = summary[summary["test"].str.startswith("official") & (summary["metric"] == "headcount_end")].set_index("method")["MAE"]
    now = fc.error_table(fc.backtest(history, ["2026-03-01"], n=fc.N_PATHS)).query("metric == 'headcount_end'").set_index("method")["MAE"]
    assert np.allclose(hold[now.index], now, atol=0.5)
