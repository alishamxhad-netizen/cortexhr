"""Tests for CX-14: the 430-row attrition risk report, SHAP drivers, plain-English reasons, the API endpoint."""
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("lightgbm")
pytest.importorskip("shap")

from cortexhr import attrition as at
from cortexhr import explain as ex
from cortexhr.paths import REPORTS_DIR, ROOT, load_sheet
from cortexhr_helpers import risk_bands


@pytest.fixture(scope="module")
def bundle():
    return at.load_attrition("attrition-v2")


@pytest.fixture(scope="module")
def rows():
    return load_sheet("attrition_scoring_2026")


@pytest.fixture(scope="module")
def built(bundle, rows):
    report, contrib = ex.risk_report(bundle, rows)
    return report, contrib


@pytest.fixture(scope="module")
def reasons(built):
    report = built[0]
    return pd.concat([report[c] for c in ["top_reason_1", "top_reason_2", "top_reason_3"]])


# ------------------------------------------------------------------ SHAP and drivers
def test_every_model_input_has_a_driver(bundle):
    assert {ex.driver_of(f) for f in bundle["features"]} <= set(ex.DRIVERS)
    with pytest.raises(KeyError):
        ex.driver_of("a_new_column")


@pytest.mark.filterwarnings("ignore:LightGBM binary classifier")
def test_shap_adds_up_exactly_and_drivers_keep_the_sum(bundle, rows):
    import shap
    X = bundle["pipeline"].named_steps["features"].transform(rows)
    for part in bundle["pipeline"].named_steps["model"].calibrated_classifiers_:
        explainer = shap.TreeExplainer(part.estimator)
        sv = np.asarray(explainer.shap_values(X))
        assert np.allclose(sv.sum(axis=1) + np.ravel(explainer.expected_value)[-1], part.estimator.predict(X, raw_score=True), atol=1e-6)
    shap_df, _ = ex.shap_values(bundle, rows)
    assert np.allclose(ex.driver_contributions(shap_df).sum(axis=1), shap_df.sum(axis=1))


def test_reasons_only_use_drivers_that_raise_the_score():
    contrib = pd.Series({"engagement": 0.4, "manager_changes": -0.3, "pay": 0.2})
    r = pd.Series({"last_engagement_score": 2.0, "manager_changes_12m": 0, "comp_ratio": 0.8, "annual_fixed_pay": 5e5})
    t = pd.Series({"last_engagement_score": 3.6, "manager_changes_12m": 0, "comp_ratio": 1.0, "annual_fixed_pay": 6e5})
    parts = pd.Series({"last_engagement_score": 0.4, "manager_changes_12m": -0.3, "comp_ratio": 0.2, "log_annual_fixed_pay": 0.0})
    out = ex.top_reasons(contrib, r, t, parts)
    assert out[0].startswith("Engagement survey score was 2.0") and out[1].startswith("Paid 20% below")
    assert out[2] == ex.NOTHING_ELSE                                       # the manager driver lowers the score


# ------------------------------------------------------------------ the report
def test_430_rows_in_the_sample_format(built):
    report = built[0]
    assert all(ex.check_format(report, load_sheet("sample_attrition_risk")).values())
    assert len(report) == 430 and report["risk_score_12m"].between(0, 1).all() and (report["model_version"] == "attrition-v2").all()


def test_every_row_says_it_needs_human_review(built):
    assert built[0]["model_note"].str.startswith("Needs human review").all()


def test_bands_follow_the_rule_on_the_shown_score(built):
    report = built[0]
    assert (risk_bands(report["risk_score_12m"]) == report["risk_band"].to_numpy()).all()
    assert report.groupby("risk_score_12m")["risk_band"].nunique().max() == 1          # equal score, equal band
    assert (report["risk_band"] == "High").sum() == 43


def test_reasons_are_plain_english(reasons):
    assert reasons.notna().all() and (reasons.str.len().between(10, 160)).all()
    assert not reasons.str.contains(r"_|\bnan\b|missingindicator|\bhist\b|comp ratio|wfh share", case=False).any()
    assert reasons.str.match(r"^[A-Z0-9]").all()


def test_no_blaming_or_age_wording(reasons):
    assert not reasons.str.contains(r"short tenure|hopper|\bold\b|\bage\b|\bretire", case=False).any()


def test_sensitive_drivers_never_quote_a_number(reasons):
    sensitive = reasons[reasons.str.contains("Attendance or leave|Career stage")]
    assert len(sensitive) > 0 and not sensitive.str.contains(r"\d").any()


def test_a_typical_value_is_never_presented_as_unusual():
    assert ex._typical("last_engagement_score", 3.6, 3.6, "3.6") == "(close to the typical 3.6)"
    assert ex._typical("last_engagement_score", 2.0, 3.6, "3.6") == "(typical 3.6)"
    assert ex._typical("manager_changes_12m", 0, 0, "0") == "(close to the typical 0)"
    assert ex._typical("commute_distance_km", 44, 10, "10 km") == "(typical 10 km)"


def test_tenure_wording_fits_the_person():
    t = pd.Series(dtype=float)
    new = pd.Series({"tenure_months": 8, "months_since_last_promotion": 8, "never_promoted": 1})
    long = pd.Series({"tenure_months": 46, "months_since_last_promotion": 46, "never_promoted": 1})
    parts = pd.Series({"tenure_months": 0.2, "never_promoted": 0.0})
    assert ex.sentence("time_in_position", new, t, parts).startswith("Joined 8 months ago: the first two years")
    assert "first two years" not in ex.sentence("time_in_position", long, t, parts)


def test_the_exported_csv_is_the_current_report(built, bundle):
    saved = pd.read_csv(REPORTS_DIR / "cx14_attrition_risk_2026.csv")
    report = built[0]
    assert list(saved.columns) == ex.OUTPUT_COLUMNS and len(saved) == 430
    if bundle.get("rebuilt_on_load"):          # other library versions: v2 rebuilt, its calibration shifts a little
        assert np.allclose(saved["risk_score_12m"], report["risk_score_12m"], atol=0.05)
        assert (saved["risk_band"] == report["risk_band"]).mean() >= 0.97
        assert (saved["top_reason_1"] == report["top_reason_1"]).mean() >= 0.90
    else:                                      # the same versions: the same numbers
        assert np.allclose(saved["risk_score_12m"], report["risk_score_12m"], atol=0.002)
        assert (saved["risk_band"] == report["risk_band"]).mean() >= 0.99


# ------------------------------------------------------------------ the API
@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from api_skeleton.app.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def users():
    u = pd.read_csv(ROOT / "mock_services" / "mock_data" / "demo_users.csv")
    return {role: u.loc[u["role"] == role, "employee_id"].iloc[0] for role in ["HR", "ADMIN", "EMPLOYEE"]}


def test_api_gives_hr_the_explained_row(client, users, built):
    report = built[0].set_index("employee_id", drop=False)
    for role in ["HR", "ADMIN"]:
        r = client.get("/v1/attrition/risk/EMP-0599", headers={"X-Demo-User": users[role]})
        assert r.status_code == 200
        assert r.json() == report.loc["EMP-0599"].to_dict()
        assert "human review" in r.json()["model_note"]


def test_api_refuses_employees_and_strangers(client, users):
    assert client.get("/v1/attrition/risk/EMP-0599", headers={"X-Demo-User": users["EMPLOYEE"]}).status_code == 403
    assert client.get("/v1/attrition/risk/EMP-0599").status_code == 401
    assert client.get("/v1/attrition/risk/EMP-0599", headers={"X-Demo-User": "EMP-9999"}).status_code == 401
    assert client.get("/v1/attrition/risk/EMP-9999", headers={"X-Demo-User": users["HR"]}).status_code == 404


def test_health_shows_the_attrition_batch(client):
    body = client.get("/v1/health").json()
    assert body["attrition"]["model_version"] == "attrition-v2" and body["attrition"]["rows"] == 430
