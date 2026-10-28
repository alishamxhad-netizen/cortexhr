"""Tests for the CX-08 anomaly service. They use FastAPI's TestClient (no server needed, no vault needed).

The client is opened once for the module, which runs the app's start-up exactly once, like a real server.
"""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api_skeleton.app.main import app
from api_skeleton.app.schemas import MAX_BATCH_ROWS
from cortexhr import scoring
from cortexhr.paths import REPORTS_DIR, load_sheet


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:          # runs the lifespan: models are loaded here, once
        yield c


@pytest.fixture(scope="module")
def pay():
    return load_sheet("payroll_monthly_features")


@pytest.fixture(scope="module")
def att():
    return load_sheet("attendance_monthly_features")


def as_json(df: pd.DataFrame, record_id: str | None = None) -> list[dict]:
    """Sheet rows -> JSON request rows (blank cells become null)."""
    if record_id is not None:
        key = "payroll_item_id" if "payroll_item_id" in df else "attendance_feature_id"
        df = df[df[key] == record_id]
    return [{k: (None if pd.isna(v) else v) for k, v in r.items()} for r in df.to_dict(orient="records")]


# ------------------------------------------------------------------ 1. health + models load once
def test_health_shows_both_versioned_models(client):
    body = client.get("/v1/health").json()
    assert body["status"] == "ok"
    assert body["models"]["payroll"]["model_version"] == "iforest-payroll-1.0"
    assert body["models"]["attendance"]["model_version"] == "iforest-attendance-1.0"
    assert body["models"]["payroll"]["trained_on"]["rows"] == 7355


def test_models_load_once_not_per_request(client, pay, att):
    before = scoring.LOAD_COUNT
    for _ in range(5):
        client.post("/v1/anomaly/payroll", json=as_json(pay.head(1))[0])
        client.post("/v1/anomaly/attendance", json=as_json(att.head(1))[0])
    assert scoring.LOAD_COUNT == before == client.get("/v1/health").json()["models_loaded_times"]


# ------------------------------------------------------------------ 2. both endpoints return the official format
def test_payroll_endpoint_returns_the_official_format(client, pay):
    r = client.post("/v1/anomaly/payroll", json=as_json(pay, "PI-001855")[0])     # a decimal slip
    assert r.status_code == 200
    body = r.json()
    assert list(body) == list(load_sheet("sample_anomaly_results").columns)
    assert body["flagged"] == "Y" and body["reason_code"] == "GROSS_ABOVE_NORM"
    assert body["money_at_risk"] == pytest.approx(509293.44)
    assert body["model_version"] == "iforest-payroll-1.0" and body["period"] == "2025-08-01"


def test_attendance_endpoint_returns_the_official_format(client, att):
    hours = att.loc[[att["avg_hours_worked"].idxmax()]]                                 # the longest days on file
    body = client.post("/v1/anomaly/attendance", json=as_json(hours)[0]).json()
    assert list(body) == list(load_sheet("sample_anomaly_results").columns)
    assert body["flagged"] == "Y" and body["reason_code"] == "IMPOSSIBLE_HOURS"
    assert body["money_at_risk"] is None and body["model_version"] == "iforest-attendance-1.0"


def test_a_normal_row_is_not_flagged(client, pay, att):
    for path, row in [("/v1/anomaly/attendance", as_json(att, "AF-00001")[0]),
                      ("/v1/anomaly/payroll", as_json(pay, "PI-000002")[0])]:
        body = client.post(path, json=row).json()
        assert body["flagged"] == "N" and body["reason_code"] is None and body["money_at_risk"] is None


def test_a_second_payment_for_a_month_already_paid_is_caught(client, pay):
    row = as_json(pay, "PI-000002")[0] | {"payroll_item_id": "PI-NEW-001"}     # same person + month, new id
    body = client.post("/v1/anomaly/payroll", json=row).json()
    assert body["reason_code"] == "DUPLICATE_PAYMENT" and body["money_at_risk"] == pytest.approx(row["net_pay"])


# ------------------------------------------------------------------ 3. bad input -> clear 422
@pytest.mark.parametrize("change, field", [
    ({"scheduled_days": None}, "scheduled_days"),                  # missing / null
    ({"present_days": "twenty"}, "present_days"),                  # wrong type
    ({"present_days": 45}, "present_days"),                        # impossible number
    ({"month": "2026-09-15"}, "month"),                            # not the first day of a month
    ({"employee_id": "12345"}, "employee_id"),                     # wrong id format
    ({"present_day": 20}, "present_day"),                          # misspelt field
    ({"present_days": 21, "scheduled_days": 20}, "(whole request)"),   # days do not add up
])
def test_bad_attendance_input_returns_a_clear_422(client, att, change, field):
    row = as_json(att, "AF-00001")[0] | change
    if change.get("scheduled_days", 0) is None:
        row.pop("scheduled_days")
    r = client.post("/v1/anomaly/attendance", json=row)
    assert r.status_code == 422
    body = r.json()
    assert body["error"] == "invalid_input" and body["message"].startswith("The request has")
    assert field in [p["field"] for p in body["problems"]]
    assert all(p["problem"] for p in body["problems"])


@pytest.mark.parametrize("change", [{"monthly_fixed_gross": -5}, {"gross_pay": "lots"}, {"payable_days": 40},
                                    {"variable_pay_type": "Lottery"}])
def test_bad_payroll_input_returns_422(client, pay, change):
    assert client.post("/v1/anomaly/payroll", json=as_json(pay, "PI-000002")[0] | change).status_code == 422


def test_validation_lets_real_mistakes_through_to_the_detector(client, pay):
    """Negative net pay, a 10x gross and 102 overtime hours are what we want to catch, not reject."""
    for record_id, code in [("PI-005869", "NEGATIVE_NET_PAY"), ("PI-002124", "GROSS_ABOVE_NORM"),
                            ("PI-003529", "OVERTIME_ABOVE_CAP")]:
        r = client.post("/v1/anomaly/payroll", json=as_json(pay, record_id)[0])
        assert r.status_code == 200 and r.json()["reason_code"] == code


# ------------------------------------------------------------------ 4. batch endpoint and its limits
def test_batch_scores_a_whole_run_ranked_by_money(client, pay):
    run = pay[pay["month"] == "2026-02-01"]
    body = client.post("/v1/anomaly/payroll/batch", json={"rows": as_json(run)}).json()
    money = [r["money_at_risk"] for r in body["results"]]
    assert body["rows_scored"] == len(run) and body["rows_flagged"] == len(body["results"]) > 0
    assert money == sorted(money, reverse=True)
    assert "DUPLICATE_PAYMENT" in {r["reason_code"] for r in body["results"]}
    assert body["money_at_risk_total"] == pytest.approx(sum(money), abs=0.05)


def test_batch_limits(client, pay):
    rows = as_json(pay.head(MAX_BATCH_ROWS + 1))
    too_many = client.post("/v1/anomaly/payroll/batch", json={"rows": rows})
    assert too_many.status_code == 422 and "at most 1000" in too_many.json()["problems"][0]["problem"]
    assert len(too_many.content) < 1000                                  # the 1,001 rows are not echoed back
    repeated = client.post("/v1/anomaly/payroll/batch", json={"rows": rows[:2] + rows[:1]})
    assert repeated.status_code == 422
    assert client.post("/v1/anomaly/payroll/batch", json={"rows": []}).status_code == 422
    huge = client.post("/v1/anomaly/payroll/batch", content=b" " * 2_100_000,
                       headers={"content-type": "application/json"})
    assert huge.status_code == 413


# ------------------------------------------------------------------ 5. the API gives the same answers as the audit
def test_api_matches_the_batch_audit(client, pay, att):
    """Every CX-07 flag, re-scored through the API, gets the same reason, sentence and money."""
    official = pd.read_csv(REPORTS_DIR / "cx07_flags_official.csv")
    for kind, data, key in [("payroll", pay, "payroll_item_id"), ("attendance", att, "attendance_feature_id")]:
        expected = official[official["source_dataset"] == f"{kind}_monthly_features"].set_index("record_id")
        rows = as_json(data[data[key].isin(expected.index)])
        got = pd.DataFrame(client.post(f"/v1/anomaly/{kind}/batch", json={"rows": rows}).json()["results"])
        got = got.set_index("record_id").loc[expected.index]
        assert (got["reason_code"] == expected["reason_code"]).all()
        assert (got["reason_text"] == expected["reason_text"]).all()
        assert np.allclose(got["money_at_risk"].astype(float), expected["money_at_risk"], equal_nan=True)


def test_saved_models_are_up_to_date(pay):
    """If the data or the detector code changes, this fails until models/ is rebuilt (python -m cortexhr.scoring)."""
    saved = scoring.load_bundles()["payroll"]
    fresh = scoring.build_payroll_bundle(pay)
    assert saved["trained_on"]["csv_md5"] == fresh["trained_on"]["csv_md5"], "the data changed: rebuild models/"
    if not saved["same_library_versions"]:
        pytest.skip(f"models/ was built with scikit-learn {saved['library_versions']['scikit-learn']}; "
                    "a forest refitted with another version differs, so only the data check applies here")
    pd.testing.assert_frame_equal(scoring.score_payroll(pay, saved), scoring.score_payroll(pay, fresh))


def test_scores_do_not_depend_on_the_last_digits(pay):
    """models/ may be built on one computer and used on another, where the same score can differ in the
    15th decimal place. Flags, reasons, money AND the 0-1 score must stay the same."""
    saved = scoring.load_bundles()["payroll"]
    other_computer = saved | {"train_scores": saved["train_scores"] * (1 + 1e-15)}
    pd.testing.assert_frame_equal(scoring.score_payroll(pay, saved), scoring.score_payroll(pay, other_computer))
