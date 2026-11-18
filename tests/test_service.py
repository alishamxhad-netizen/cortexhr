"""Tests for CX-17: one versioned API for every model, settings from environment variables, request ids and clear
errors, the try-it page, and the smoke test (run here in-process with the same checks the live service gets)."""
import inspect
import logging
from datetime import date

import pytest
from fastapi.testclient import TestClient

import smoke_test
from api_skeleton.app import main
from api_skeleton.app.main import API_VERSION, app
from api_skeleton.app.settings import load_settings
from cortexhr import hr_services, monitoring

HR, ADMIN, EMP = "EMP-0011", "EMP-0099", "EMP-0188"
ANALYST = ("Data Analyst with 3 years of experience. Skills: SQL, Python, Excel, Power BI, Tableau, statistics, data cleaning, "
           "dashboards, A/B testing. Built weekly sales dashboards in Power BI and automated SQL reports for the finance team.")


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:                     # runs the lifespan: every model is loaded here, once
        app.state.dialogue.fixed_today = date(2026, 10, 30)
        yield c


def hr(user=HR):
    return {"X-Demo-User": user}


# ------------------------------------------------------------------ one service, every model, loaded once
def test_health_lists_every_model_loaded_once(client):
    for _ in range(3):
        client.post("/v1/pay/band", json={"role_id": "R002", "prior_experience_years": 4})
        client.get("/v1/forecast")
    h = client.get("/v1/health").json()
    assert h["status"] == "ok" and h["api_version"] == API_VERSION
    assert h["load_counts"] == {"anomaly": 1, "chat": 1, "attrition": 1, "resumes": 1, "pay_band": 1, "forecast": 1}
    assert h["models"]["payroll"]["model_version"] == "iforest-payroll-1.0" and h["attrition"]["model_version"] == "attrition-v2"
    assert (h["resumes"]["model_version"], h["pay_band"]["model_version"], h["forecast"]["model_version"]) == \
        ("resume-rank-1.1", "pay-band-1.0", "headcount-flow-1.0")
    assert h["process"]["requests_served"] >= 6 and h["settings"]["hr_url"] == "in-process"


def test_the_smoke_test_passes_against_the_app(client):
    def send(method, path, headers, body, timeout):
        r = client.request(method, path, headers=headers, json=body)
        return r.status_code, r.text, 1.0
    results = smoke_test.run(send, smoke_test.load_checks())
    assert all(r["ok"] for r in results), [r for r in results if not r["ok"]]
    covered = {r["model"] for r in results}
    assert len(results) == 13 and {"iforest-attendance-1.0", "iforest-payroll-1.0", "chat intent", "attrition-v2",
                                   "resume-rank-1.1", "pay-band-1.0", "headcount-flow-1.0", "monitor-1.0"} <= covered


def test_the_smoke_test_explains_a_failure():
    check = {"status": 200, "expect": [["low", "eq", 1], ["missing.field", "eq", 2], ["$text", "contains", "low"]]}
    assert smoke_test.evaluate(check, 500, '{"low": 3}') == ["status 500, expected 200", "low = 3, expected eq 1",
                                                             "missing.field missing"]
    assert smoke_test.pick({"rows": [{"v": 1}, {"v": 2}]}, "rows.1.v") == 2


def test_every_v1_endpoint_is_listed_in_the_readme():
    from cortexhr.paths import ROOT
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    routes = {r.path for r in app.routes if getattr(r, "path", "").startswith("/v1/")}
    missing = sorted(p for p in routes if f"`{p}`" not in readme)
    assert len(routes) == 14 and not missing, missing


# ------------------------------------------------------------------ pay bands
def test_pay_band_gives_the_saved_models_answer(client):
    b = client.post("/v1/pay/band", json={"role_id": "R002", "prior_experience_years": 4}).json()
    assert (b["low"], b["mid"], b["high"], b["model_version"]) == (460000, 510000, 565000, "pay-band-1.0")
    roles = client.get("/v1/pay/roles").json()
    assert len(roles) == 47 and roles[0] == {"role_id": "R002", "department_id": "D01", "department": "Engineering", "job_level": 1,
                                             "band_min_2026": 400000, "band_mid_2026": 500000, "band_max_2026": 650000,
                                             "past_hires": 279}


@pytest.mark.parametrize("field", ["gender", "age", "career_gap_months", "religion", "date_of_birth"])
def test_pay_band_refuses_protected_details(client, field):
    r = client.post("/v1/pay/band", json={"role_id": "R002", "prior_experience_years": 4, field: "x"})
    assert r.status_code == 422 and "never used" in r.json()["problems"][0]["problem"]


def test_pay_band_bad_input(client):
    post = lambda body: client.post("/v1/pay/band", json=body)
    assert post({"role_id": "R999", "prior_experience_years": 4}).status_code == 404
    assert post({"role_id": "R002", "prior_experience_years": 46}).status_code == 422
    assert post({"role_id": "R002", "prior_experience_years": 4, "bonus": 1}).status_code == 422   # unknown field
    assert post({"role_id": "role-2", "prior_experience_years": 4}).status_code == 422


# ------------------------------------------------------------------ resumes
def test_resume_ranking_is_for_hr_and_admin_only(client):
    body = {"job_id": "J03", "resumes": [{"resume_text": ANALYST}]}
    assert client.post("/v1/resumes/rank", json=body).status_code == 401
    assert client.post("/v1/resumes/rank", json=body, headers=hr(EMP)).status_code == 403
    assert client.post("/v1/resumes/rank", json=body, headers=hr(ADMIN)).status_code == 200


def test_resume_ranking_masks_personal_details(client):
    twin = "Priya Nair | priya.nair@mail.example | Chennai\nGender: Female  Date of birth: 12/03/1990\n" + ANALYST
    r = client.post("/v1/resumes/rank", json={"job_id": "J03", "resumes": [{"resume_text": ANALYST}, {"resume_text": twin}]},
                    headers=hr()).json()
    assert [x["resume_id"] for x in r["ranked"]] == ["R1", "R2"] and r["ranked"][0]["score"] == r["ranked"][1]["score"]
    assert r["job_title"] == "Data Analyst" and "human review" in r["note"] and r["ranked"][0]["explanation"].startswith("73/100")
    assert len(client.get("/v1/resumes/jobs").json()) == 10


def test_resume_ranking_bad_input(client):
    post = lambda body: client.post("/v1/resumes/rank", json=body, headers=hr())
    assert post({"job_id": "J99", "resumes": [{"resume_text": ANALYST}]}).status_code == 404
    assert post({"job_id": "J03", "resumes": [{"resume_text": ANALYST}] * 51}).status_code == 422
    assert post({"job_id": "J03", "resumes": [{"resume_id": "a", "resume_text": ANALYST}] * 2}).status_code == 422
    assert post({"job_id": "J03", "resumes": [{"resume_text": ANALYST, "gender": "F"}]}).status_code == 422


# ------------------------------------------------------------------ forecast and attrition
def test_forecast_endpoint(client):
    f = client.get("/v1/forecast").json()
    assert f["model_version"] == "headcount-flow-1.0" and len(f["rows"]) == 6 and "not a promise" in f["note"]
    assert f["rows"][-1]["forecast_value"] == 449.2
    assert len(client.get("/v1/forecast", params={"department_id": "D01"}).json()["rows"]) == 6
    assert client.get("/v1/forecast", params={"department_id": "D01", "metric": "exits"}).status_code == 404
    assert client.get("/v1/forecast", params={"metric": "salary"}).status_code == 422
    assert client.get("/v1/forecast", params={"department_id": "Sales"}).status_code == 422


def test_attrition_list_is_filtered_sorted_and_for_hr_only(client):
    r = client.get("/v1/attrition/risk", params={"band": "High", "limit": 5}, headers=hr()).json()
    scores = [x["risk_score_12m"] for x in r["rows"]]
    assert r["matching"] == 43 and r["returned"] == 5 and scores == sorted(scores, reverse=True)
    assert all(x["risk_band"] == "High" for x in r["rows"])
    sales = client.get("/v1/attrition/risk", params={"department_id": "D04", "limit": 100}, headers=hr()).json()
    assert {x["department_id"] for x in sales["rows"]} == {"D04"}
    assert client.get("/v1/attrition/risk", headers=hr(EMP)).status_code == 403
    assert client.get("/v1/attrition/risk").status_code == 401
    assert client.get("/v1/attrition/risk", params={"band": "Extreme"}, headers=hr()).status_code == 422


# ------------------------------------------------------------------ the chat now answers from the real models
def ask(client, message, session):
    return client.post("/v1/chat", json={"message": message, "session_id": session}, headers=hr()).json()


def test_chat_answers_from_the_real_models(client):
    report = app.state.risk["report"]
    sales = report[report["department_id"] == "D04"]
    r = ask(client, "who is at risk of leaving in Sales", "real-1")
    assert r["reply"].startswith(f"{(sales['risk_band'] == 'High').sum()} of {len(sales)}") and "attrition-v2" in r["reply"]
    r = ask(client, "forecast headcount for next quarter", "real-2")
    assert "about 449" in r["reply"] and "headcount-flow-1.0" in r["reply"]
    r = ask(client, "suggest a salary band for Data Analyst", "real-3")
    assert "pay-band-1.0" in r["reply"] and "7,50,000" in r["reply"] and "guidance, not a decision" in r["reply"]
    r = ask(client, "score this resume for Data Analyst", "real-4")
    assert "/v1/resumes/rank" in r["reply"]


# ------------------------------------------------------------------ settings, request ids, errors
def test_settings_come_from_environment_variables():
    s = load_settings({"CORTEXHR_ENV": "production", "CORTEXHR_TODAY": "2026-10-30", "CORTEXHR_THREADS": "2",
                       "CORTEXHR_CORS_ORIGINS": "https://a.example, https://b.example", "CORTEXHR_LOG_LEVEL": "WARNING"})
    assert (s.env, s.today_date(), s.threads, s.cors_origins, s.log_level) == \
        ("production", date(2026, 10, 30), 2, ("https://a.example", "https://b.example"), "warning")
    d = load_settings({})
    assert (d.env, d.hr_url, d.today, d.threads, d.cors_origins) == ("development", "in-process", None, 40, ("*",))
    for bad in [{"CORTEXHR_LOG_LEVEL": "loud"}, {"CORTEXHR_TODAY": "30/10/2026"}, {"CORTEXHR_THREADS": "0"},
                {"CORTEXHR_MAX_SESSIONS": "-1"}]:
        with pytest.raises(ValueError):
            load_settings(bad)


def test_hr_service_runs_in_process_unless_a_url_is_set(monkeypatch):
    monkeypatch.delenv("CORTEXHR_HR_URL", raising=False)
    assert hr_services.client_from_env().base_url == "in-process mock"
    monkeypatch.setenv("CORTEXHR_HR_URL", "http://127.0.0.1:9000")
    assert hr_services.client_from_env().base_url == "http://127.0.0.1:9000"


def test_every_response_carries_a_request_id_and_the_version(client):
    r = client.get("/v1/forecast")
    assert len(r.headers["X-Request-ID"]) == 12 and r.headers["X-API-Version"] == API_VERSION
    assert client.get("/v1/forecast", headers={"X-Request-ID": "trace-42"}).headers["X-Request-ID"] == "trace-42"
    assert client.get("/v1/forecast", headers={"X-Request-ID": "bad id; drop table"}).headers["X-Request-ID"] != "bad id; drop table"


def test_an_unexpected_error_is_a_json_500_with_the_id_in_the_log(client, monkeypatch):
    lines = []
    handler = logging.Handler()
    handler.emit = lambda record: lines.append(record.getMessage())
    main.log.addHandler(handler)
    monkeypatch.setattr(app.state.pay, "recommend", lambda *a, **k: 1 / 0)
    try:
        r = client.post("/v1/pay/band", json={"role_id": "R002", "prior_experience_years": 4})
    finally:
        main.log.removeHandler(handler)
    body = r.json()
    assert r.status_code == 500 and body["error"] == "internal_error" and body["request_id"] == r.headers["X-Request-ID"]
    assert "ZeroDivisionError" not in r.text                                    # no internals leak to the caller
    assert any(f"rid={body['request_id']}" in line and "unhandled error" in line for line in lines)


def test_health_answers_without_waiting_for_a_worker_thread():
    assert inspect.iscoroutinefunction(main.health)          # the load-test fix: never queued behind model calls


def test_try_it_page_and_its_checks(client):
    page = client.get("/")
    assert page.status_code == 200 and "text/html" in page.headers["content-type"]
    for needed in ["AI-generated, for human review", "/v1/pay/band", "/v1/pay/roles", "/static/smoke_checks.json"]:
        assert needed in page.text
    assert client.get("/static/smoke_checks.json").json()["checks"] == smoke_test.load_checks()["checks"]


# ------------------------------------------------------------------ monitoring (CX-18)
def test_monitoring_endpoint_returns_the_latest_status(client):
    m = client.get("/v1/monitoring").json()
    assert m["status"] in ("OK", "WATCH", "ALERT") and m["monitor_version"] == "monitor-1.0" and "every 6 hours" in m["schedule"]
    assert [f["feature"] for f in m["drift"]["features"]] == [f.column for f in monitoring.DRIFT_FEATURES]
    gender = [c for c in m["fairness"]["pay"]["comparisons"] if c["by"] == "gender"]
    assert gender and all(c["status"] == "SKIPPED" and "no protected data" in c["why"] for c in gender)   # never in the service
    assert client.get("/v1/health").json()["monitoring"] == {k: m[k] for k in ("monitor_version", "status", "checked_at")}
    # what the scheduled job does: a fresh run on the same data agrees with the live answer
    assert monitoring.compare_with_live(monitoring.run(), m)["status"] == "OK"
    assert inspect.iscoroutinefunction(main.monitoring_status)   # reads memory only, like /v1/health
