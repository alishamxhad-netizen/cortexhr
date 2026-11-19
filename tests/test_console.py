"""Tests for the CX-19 Insights Console: every tab against the real API (in this process, exactly as the console calls
the live service), the review label on every AI output, friendly messages instead of crashes, the API address from an
environment variable, and a page that lets a free host sleep."""
import json
import os
import re
import subprocess
import sys
from types import SimpleNamespace

import httpx
import pytest

gr = pytest.importorskip("gradio")                  # the console's own library; the oldest-versions run has no Gradio

from fastapi.testclient import TestClient

from api_skeleton.app.main import app as api_app
from console import CONSOLE_VERSION
from console import app as ca
from console import make_examples
from console import views as v
from console.api import ENV_VAR, CortexAPI, FriendlyError, api_url
from cortexhr.paths import ROOT

HR, EMPLOYEE = "EMP-0011", "EMP-0188"
FRIENDLY = "Couldn't get an answer"


@pytest.fixture(scope="module")
def live():
    """The real API app in this process: the console's client talks to it as it talks to the live API."""
    with TestClient(api_app) as client:
        ca.use_api(CortexAPI(client=client))
        yield client
    ca.use_api(None)


def fake(status=200, body=None, raise_=None, headers=None, text=None):
    """A console client whose API always gives one answer (or one network failure)."""
    def answer(request):
        if raise_ is not None:
            raise raise_
        if text is not None:
            return httpx.Response(status, text=text, headers=headers or {})
        return httpx.Response(status, json=body, headers=headers or {})
    return CortexAPI(client=httpx.Client(base_url="http://api.test", transport=httpx.MockTransport(answer)))


def request(session="test-session"):
    return SimpleNamespace(session_hash=session)


# ------------------------------------------------------------------ the API address
def test_the_api_address_comes_from_an_environment_variable():
    assert api_url({ENV_VAR: " https://cortexhr-api-xq7p.onrender.com/ "}) == "https://cortexhr-api-xq7p.onrender.com"
    assert api_url({}) == "http://127.0.0.1:8000"                                  # a local API by default
    for wrong in ["cortexhr-api.onrender.com", "https://host/v1 path", "ftp://host"]:
        with pytest.raises(ValueError):
            api_url({ENV_VAR: wrong})
    run = subprocess.run([sys.executable, "-m", "console"], cwd=ROOT, capture_output=True, text=True, timeout=60,
                         env=os.environ | {ENV_VAR: "not-an-address"})
    assert run.returncode == 2 and ENV_VAR in run.stderr                          # stops before starting, says why


# ------------------------------------------------------------------ friendly errors
@pytest.mark.parametrize("status, body, kind, words", [
    (401, {"detail": {"error": "not_signed_in", "message": "Send X-Demo-User"}}, "not_signed_in", "Choose who you are"),
    (403, {"detail": {"error": "not_allowed", "message": "This is for HR and Admin only."}}, "not_allowed", "Only HR and Admin"),
    (404, {"detail": {"error": "not_found", "message": "EMP-9999 is not in the batch."}}, "not_found", "EMP-9999 is not in the batch."),
    (413, {"error": "request_too_large", "message": "..."}, "too_large", "too much to check in one go"),
    (422, {"error": "invalid_input", "message": "The request has 1 problem.",
           "problems": [{"field": "gross_pay", "problem": "Input should be a valid number", "you_sent": "abc"}]},
     "invalid_input", "The request has 1 problem."),
    (500, {"error": "internal_error", "request_id": "abc123def456", "message": "..."}, "server_error", "abc123def456"),
    (503, {}, "busy", "can't reach the AI service"),
])
def test_api_errors_become_friendly_messages(status, body, kind, words):
    with pytest.raises(FriendlyError) as e:
        fake(status, body).get("/v1/anything")
    assert e.value.kind == kind and words in e.value.message
    card = v.problem(e.value.message, e.value.problems)
    assert card.startswith("⚠️") and "Traceback" not in card and "{" not in card     # no stack trace, no raw JSON
    if kind == "invalid_input":
        assert "gross pay" in card and "valid number" in card and "abc" in card     # says which field and what was sent


def test_network_problems_become_friendly_messages():
    for error, kind, words in [(httpx.ReadTimeout("slow"), "timeout", "about a minute to wake up"),
                               (httpx.ConnectError("refused"), "unreachable", "can't reach the AI service"),
                               (httpx.RemoteProtocolError("cut"), "unreachable", "Please try again")]:
        with pytest.raises(FriendlyError) as e:
            fake(raise_=error).get("/v1/health")
        assert e.value.kind == kind and words in e.value.message and e.value.reference.startswith("con-")
    with pytest.raises(FriendlyError) as e:
        fake(200, text="<html>not json</html>").get("/v1/health")
    assert e.value.kind == "bad_answer" and e.value.reference in e.value.message      # quotes a reference


def test_no_tab_crashes_when_the_api_fails():
    """Every handler answers with a friendly card, whatever the API does: down, refusing, or answering nonsense."""
    calls = [lambda: ca.show_people(HR, "High", "ALL", 10), lambda: ca.look_up(HR, "298"),
             lambda: ca.check_one("payslip_normal", ""), lambda: ca.check_run(),
             lambda: ca.ask("hello", [], EMPLOYEE, request())[0][-1]["content"],
             lambda: ca.rank(HR, "J03", ca.example_resumes("J03")), lambda: ca.show_forecast("ALL", "headcount_end")[1],
             lambda: ca.show_band("R002", 4), lambda: ca.connect()[0]]
    for client, words in [(fake(raise_=httpx.ConnectError("down")), "can't reach the AI service"),
                          (fake(500, {"error": "internal_error", "request_id": "rid42"}), "rid42"),
                          (fake(200, {"unexpected": "shape"}), "unexpected went wrong")]:   # a KeyError inside the console
        ca.use_api(client)
        try:
            for call in calls:
                out = call()
                assert FRIENDLY in out or "Not connected" in out, out
                assert words in out and "Traceback" not in out
        finally:
            ca.use_api(None)


# ------------------------------------------------------------------ the tabs, against the real API
def test_people_at_risk(live):
    out = ca.show_people(HR, "High", "ALL", 10)
    api = live.get("/v1/attrition/risk", params={"band": "High", "limit": 10}, headers={"X-Demo-User": HR}).json()
    assert out.startswith(v.LABEL) and "Needs human review" in out and f"**{api['matching']} people**" in out
    shown = re.findall(r"\*\*(EMP-\d{4})\*\* · [^·]+ · \*\*(\d+)%\*\*", out)
    assert shown == [(r["employee_id"], str(round(r["risk_score_12m"] * 100))) for r in api["rows"]]   # the API's numbers
    assert all(r["top_reason_1"] in out for r in api["rows"])
    assert "\n    - " in out.split("10. ")[1]                                    # item 10 keeps its reasons under it
    sales = ca.show_people(HR, "All", "D04", 5)
    assert "in Sales" in sales and all(" · Sales · " in line for line in sales.splitlines() if line.startswith(tuple("12345")))
    refused = ca.show_people(EMPLOYEE, "High", "ALL", 10)                           # an employee never sees scores
    assert FRIENDLY in refused and "Only HR and Admin" in refused and "EMP-0" not in refused


def test_looking_up_one_employee(live):
    for typed in ["EMP-0599", "emp 599", "599", "EMP599"]:
        assert ca.employee_id(typed) == "EMP-0599"
    out = ca.look_up(HR, "599")
    assert out.startswith(v.LABEL) and "**EMP-0599**" in out and "High band" in out
    assert "is not in the 2026-09-30 batch" in ca.look_up(HR, "9999")              # the API's own explanation
    assert "like EMP-0298" in ca.look_up(HR, "Hemant")                              # checked before calling the API


def test_payroll_checks(live):
    run = ca.check_run()
    assert run.startswith(v.LABEL) and "418 payslips checked, 14 flagged, Rs 9,75,239 at risk" in run   # as in CX-08
    slip = ca.check_one("payslip_decimal", "")
    assert slip.startswith(v.LABEL) and "Flagged for review" in slip and "Rs 5,09,293" in slip            # as in CX-08
    normal = ca.check_one("payslip_normal", "")
    assert "Nothing unusual found" in normal and "money at risk" not in normal
    assert "Flagged for review" in ca.check_one("attendance_hours", "")
    summary, record = ca.pick_case("payslip_twice")
    assert "PI-NEW-0001" in summary and json.loads(record)["payroll_item_id"] == "PI-NEW-0001"
    broken = ca.check_one("payslip_normal", '{"gross_pay": ')
    assert FRIENDLY in broken and "not valid JSON" in broken
    edited = json.loads(ca.pick_case("payslip_normal")[1]) | {"gross_pay": "a lot"}
    wrong = ca.check_one("payslip_normal", json.dumps(edited))
    assert FRIENDLY in wrong and "gross pay" in wrong and "a lot" in wrong           # the API's 422, in plain words


def test_the_assistant(live):
    history, box = ca.ask("How many casual leaves do I have left?", [], EMPLOYEE, request("s1"))
    assert box == "" and history[0] == {"role": "user", "content": "How many casual leaves do I have left?"}
    first = history[1]["content"]
    assert "10 casual leave days" in first and v.REVIEW in first and "HR records" in first
    history, _ = ca.ask("and sick leave?", history, EMPLOYEE, request("s1"))       # same page: the API remembers the topic
    assert "12 sick leave days" in history[-1]["content"] and "a follow-up on" in history[-1]["content"]
    refused = ca.ask("How much does my colleague earn?", [], EMPLOYEE, request("s2"))[0][-1]["content"]
    assert "cannot share another person's pay" in refused and v.REVIEW in refused
    hr = ca.ask("Who is at risk of leaving in Sales?", [], HR, request("s3"))[0][-1]["content"]
    assert "Sales" in hr and "CortexHR models" in hr
    assert ca.ask("   ", [{"role": "user", "content": "x"}], EMPLOYEE, request())[0] == [{"role": "user", "content": "x"}]
    assert "under 500 characters" in ca.ask("x" * 501, [], EMPLOYEE, request())[0][-1]["content"]
    assert ca.new_conversation() == ([], "")
    assert re.fullmatch(r"console-[A-Za-z0-9_-]{1,30}", ca.session_id(request("a b/c!" * 9)))
    assert ca.session_id(None).startswith("console-")


def test_the_resume_screener(live):
    text = ca.example_resumes("J03")
    assert len(ca.split_resumes(text)) == 6
    out = ca.rank(HR, "J03", text)
    api = live.post("/v1/resumes/rank", headers={"X-Demo-User": HR}, json={"job_id": "J03", "resumes": [
        {"resume_id": f"R{i}", "resume_text": r} for i, r in enumerate(ca.split_resumes(text), 1)]}).json()
    assert out.startswith(v.LABEL) and out.count(v.REVIEW) == 1                     # the API's note is not repeated
    assert "6 resumes ranked, best first" in out and "R1 is the first resume in the box" in out
    shown = re.findall(r"\*\*(R\d)\*\* · \*\*(\d+) / 100\*\*", out)
    assert shown == [(r["resume_id"], f"{r['score']:.0f}") for r in api["ranked"]]  # the API's ranking and scores
    assert FRIENDLY in ca.rank(EMPLOYEE, "J03", text) and "Only HR and Admin" in ca.rank(EMPLOYEE, "J03", text)
    assert "at least one resume" in ca.rank(HR, "J03", "  ")
    assert "up to 50" in ca.rank(HR, "J03", "\n---\n".join(["a resume with enough words in it to score"] * 51))
    assert "too short" in ca.rank(HR, "J03", "Python, SQL\n---\n" + text)
    assert "SQL" in ca.show_job("J03") and "never scored" in ca.show_job("J03")


def test_the_forecast(live):
    chart, table = ca.show_forecast("ALL", "headcount_end")
    api = live.get("/v1/forecast", params={"department_id": "ALL", "metric": "headcount_end"}).json()
    assert v.REVIEW in chart and chart.count("<svg") == 1 and 'role="img"' in chart
    assert table.startswith(v.LABEL) and table.count("| **") == 6
    for r in api["rows"]:
        value = v.number(r["forecast_value"])
        assert f"**{value}**" in table and f"{v.number(r['lower_80'])} to {v.number(r['upper_80'])}" in table
        assert value in chart and v.month(r["forecast_month"]) in chart             # the chart shows the same numbers
    dept_chart, dept_table = ca.show_forecast("D01", "headcount_end")
    assert "Engineering" in dept_chart and dept_table.startswith(v.LABEL)
    empty, why = ca.show_forecast("D01", "exits")                                   # explained, without asking the API
    assert empty == "" and "whole company only" in why
    rate_chart, rate_table = ca.show_forecast("ALL", "attrition_rate_monthly_pct")
    assert "%" in rate_table and "Monthly attrition rate" in rate_chart


def test_pay_bands_and_connecting(live):
    status, models, roles = ca.connect()
    health = live.get("/v1/health").json()
    assert status.startswith("🟢 **Connected**") and health["api_version"] in status and "WATCH" in status
    for version in ["attrition-v2", "iforest-payroll-1.0", "iforest-attendance-1.0", "chat-intent-1.0",
                    "resume-rank-1.1", "headcount-flow-1.0", "pay-band-1.0"]:
        assert version in models
    assert "not loaded" not in models and "/docs" in models
    assert roles.value == "R002" and len(roles.choices) == len(live.get("/v1/pay/roles").json())
    out = ca.show_band("R002", 4)
    assert out.startswith(v.LABEL) and "Rs 4,60,000 to Rs 5,65,000 a year" in out and "middle Rs 5,10,000" in out   # CX-15
    assert "Engineering" in out and "279 past hires" in out
    assert "between 0 and 45" in ca.show_band("R002", 50) and "Choose a role" in ca.show_band(None, 4)


def test_every_ai_output_carries_the_review_label(live):
    ca.connect()
    outputs = {"people": ca.show_people(HR, "Medium", "ALL", 5), "one person": ca.look_up(HR, "599"),
               "payroll run": ca.check_run(), "one record": ca.check_one("attendance_normal", ""),
               "assistant": ca.ask("What is the leave policy?", [], EMPLOYEE, request("s4"))[0][-1]["content"],
               "screener": ca.rank(HR, "J08", ca.example_resumes("J08")),
               "forecast chart": ca.show_forecast("ALL", "hires")[0], "forecast table": ca.show_forecast("ALL", "hires")[1],
               "pay band": ca.show_band("R002", 0)}
    missing = [name for name, out in outputs.items() if v.REVIEW not in out]
    assert not missing, missing


# ------------------------------------------------------------------ the page
def test_the_page_opens_on_people_at_risk_and_can_sleep():
    demo = ca.build()
    config = demo.get_config_file()
    tabs = [c["props"]["label"] for c in config["components"] if c.get("type") == "tabitem"]
    assert tabs == ["People at risk", "Payroll checks", "HR assistant", "Resume screener", "Forecast", "Pay bands", "Help"]
    assert next(c for c in config["components"] if c.get("type") == "tabs")["props"]["selected"] == "people"
    assert config["connect_heartbeat"] is False                    # no open connection, so the free host can sleep
    assert not any(c.get("type") == "state" for c in config["components"])
    with TestClient(ca.app) as web:
        assert web.get("/healthz").json()["console"] == CONSOLE_VERSION
        page = web.get("/")
        assert page.status_code == 200 and "CortexHR Insights Console" in page.text


def test_the_examples_are_the_kits_and_match_the_api(live):
    shipped = {name: json.loads((make_examples.OUT / f"{name}.json").read_text(encoding="utf-8"))
               for name in ["records", "resumes", "jobs"]}
    assert shipped == {"records": make_examples.records(), "resumes": make_examples.resumes(), "jobs": make_examples.jobs()}
    assert list(shipped["jobs"].values()) == live.get("/v1/resumes/jobs").json()          # what the API scores against
    names = {r["department_id"]: r["department"] for r in live.get("/v1/pay/roles").json()}
    assert names == v.DEPARTMENTS
    run = json.loads(ca.PAYROLL_RUN.read_text(encoding="utf-8"))
    assert run == json.loads((ROOT / "api_skeleton" / "examples" / "payroll_run_2026_02.json").read_text(encoding="utf-8"))
    assert all(len(rs) == 6 for rs in shipped["resumes"].values()) and len(shipped["resumes"]) == 10
    assert all(rid < make_examples.TWINS_FROM for rs in shipped["resumes"].values() for rid in [r["resume_id"] for r in rs])


def test_the_console_holds_no_model_and_no_data():
    """A thin client: it never imports the project's models or reads the data folder (make_examples is a dev script)."""
    for path in sorted((ROOT / "console").glob("*.py")):
        if path.name == "make_examples.py":
            continue
        code = path.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import) cortexhr", code, re.M), path.name
        assert "03_Data" not in code and "joblib" not in code and "models/" not in code, path.name


# ------------------------------------------------------------------ the display helpers
def test_display_helpers():
    assert [v.inr(x) for x in (0, 999, 1000, 509293, 975239, 12345678, -2500.4)] == \
        ["Rs 0", "Rs 999", "Rs 1,000", "Rs 5,09,293", "Rs 9,75,239", "Rs 1,23,45,678", "-Rs 2,500"]
    assert v.month("2026-10-01") == "Oct 2026" and v.number(442.8) == "442.8" and v.number(438.0) == "438"
    assert v.item(10, "head", ["a", ""]) == "10. head\n    - a" and v.item(None, "head", ["a"]) == "head\n  - a"
    assert v.without_label(f"{v.REVIEW}: a recruiter reads every resume.") == "A recruiter reads every resume."
    assert v.chat_reply({"reply": "Hi", "intent": "greet", "confidence": 1.0, "source": "template", "fallback": False,
                         "turn_type": "new"}).endswith(f"*{v.REVIEW} · understood as \"greet\" (100% sure) · from: standard reply*")
    assert "not sure what you meant" in v.chat_reply({"reply": "?", "intent": "fallback", "confidence": 0.2,
                                                      "source": "fallback", "fallback": True})
