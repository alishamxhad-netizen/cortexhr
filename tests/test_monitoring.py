"""Tests for CX-18: the monitor (cortexhr/monitoring.py and monitor.py) and its schedule. Each check is tested twice:
it passes on the shipped models and data, and it FAILS when a problem is planted (a monitor that cannot fail
proves nothing). The live endpoint GET /v1/monitoring is tested in test_service.py."""
import base64
import gzip
import json
import subprocess
import sys
from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd
import pytest
import yaml

from cortexhr import fairness as fr
from cortexhr import monitoring as mon
from cortexhr import pay
from cortexhr import resumes as rs
from cortexhr.paths import ROOT, load_sheet
from cortexhr_helpers import psi

TODAY = date(2026, 11, 18)


@pytest.fixture(scope="module")
def data():
    return load_sheet("attrition_dataset"), load_sheet("attrition_scoring_2026")


@pytest.fixture(scope="module")
def drift(data):
    return mon.drift_check(*data, today=TODAY)


@pytest.fixture(scope="module")
def report():
    return mon.run(today=TODAY, protected_note="not used in the tests")


def row(result, feature):
    return next(r for r in result["features"] if r["feature"] == feature)


# ------------------------------------------------------------------ thresholds and status
def test_psi_verdicts_follow_the_kit_thresholds():
    assert [mon.psi_verdict(v) for v in (0, 0.0999, 0.10, 0.25, 0.2501, 3.8)] == ["OK", "OK", "WATCH", "WATCH", "ALERT", "ALERT"]
    assert mon.worst(["OK", "WATCH", "SKIPPED"]) == "WATCH" and mon.worst(["SKIPPED"]) == "OK"
    assert mon.worst(["WATCH", "ALERT", "OK"]) == "ALERT"
    assert (mon.exit_code("OK"), mon.exit_code("WATCH"), mon.exit_code("ALERT")) == (0, 0, 1)


# ------------------------------------------------------------------ drift
def test_the_8_inputs_are_the_ones_the_model_leans_on_most(data):
    """The 8 numeric columns of both files with the largest share of attrition-v2's |SHAP| on the 2026 batch."""
    share = mon.input_importance(data[1])
    in_both = [c for c in share.index if c in data[0] and c in data[1] and data[1][c].dtype.kind in "if"]
    assert [f.column for f in mon.DRIFT_FEATURES] == in_both[:8]
    for f in mon.DRIFT_FEATURES:
        assert abs(share[f.column] - f.shap_share_2026) < 0.1
    assert 74 < sum(share[f.column] for f in mon.DRIFT_FEATURES) < 76


def test_drift_is_the_kit_psi_between_the_two_files(data, drift):
    reference, current = data
    for f in mon.DRIFT_FEATURES:
        r = row(drift, f.column)
        assert r["psi"] == round(psi(reference[f.column].dropna(), current[f.column].dropna()), 3)
        assert r["verdict"] == mon.psi_verdict(r["psi"])
    assert drift["counts"] == {"OK": 4, "WATCH": 3, "ALERT": 1}
    assert (row(drift, "tenure_months")["verdict"], row(drift, "last_engagement_score")["verdict"]) == ("WATCH", "OK")


def test_the_raise_alert_comes_from_the_history_rows_and_is_acknowledged(data, drift):
    reference, current = data
    raise_row = row(drift, "months_since_last_raise")
    assert raise_row["verdict"] == "ALERT" and raise_row["psi"] > 3
    last_year = mon.same_date_last_year(reference, current)
    assert len(last_year) == 389 and set(last_year["source"]) == {"master_employee_snapshot"}
    ack = raise_row["acknowledged"]
    assert ack["holds"] and ack["psi_vs_last_year"] < 0.10 and raise_row["counts_as"] == "WATCH"
    history = reference[reference["source"] == "historical_extension"]["months_since_last_raise"]
    assert history.mean() > 11 and abs(last_year["months_since_last_raise"].mean() - current["months_since_last_raise"].mean()) < 0.5
    assert drift["status"] == "WATCH"


def test_an_acknowledgement_expires_and_needs_its_evidence(data):
    after = mon.drift_check(*data, today=date(2027, 4, 1))
    r = row(after, "months_since_last_raise")
    assert (r["counts_as"], r["acknowledged"]["holds"], r["acknowledged"]["why_not"]) == ("ALERT", False, "past the review date")
    assert after["status"] == "ALERT"
    strict = (replace(mon.ACKNOWLEDGED[0], max_psi_vs_last_year=0.001),)
    r = row(mon.drift_check(*data, acknowledged=strict, today=TODAY), "months_since_last_raise")
    assert r["counts_as"] == "ALERT" and r["acknowledged"]["why_not"] == "the evidence no longer holds"
    nothing = mon.drift_check(*data, acknowledged=(), today=TODAY)
    assert nothing["status"] == "ALERT" and row(nothing, "months_since_last_raise")["acknowledged"] is None


def test_missing_values_are_checked_next_to_psi(drift):
    rating = row(drift, "last_performance_rating")
    assert rating["verdict"] == "OK" and rating["missing_verdict"] == "WATCH"          # PSI cannot see missing values
    assert (rating["missing_reference_pct"], rating["missing_current_pct"]) == (7.6, 22.6)
    assert row(drift, "last_engagement_score")["missing_verdict"] == "OK"               # 22.1% -> 17.0%: within 10 points


def test_a_planted_shift_raises_an_alert(data):
    reference, current = data
    shifted = current.assign(last_engagement_score=current["last_engagement_score"] - 0.8, comp_ratio=current["comp_ratio"] * 1.0)
    result = mon.drift_check(reference, shifted, today=TODAY)
    assert row(result, "last_engagement_score")["verdict"] == "ALERT" and result["status"] == "ALERT"
    emptier = current.assign(commute_distance_km=current["commute_distance_km"].mask(np.arange(len(current)) % 4 == 0))
    assert row(mon.drift_check(reference, emptier, today=TODAY), "commute_distance_km")["missing_verdict"] == "WATCH"


# ------------------------------------------------------------------ twin resumes
@pytest.fixture(scope="module")
def resume_data():
    return load_sheet("resumes"), load_sheet("job_descriptions"), load_sheet("resume_bias_pairs")


def test_twins_get_the_same_score_from_the_screener_in_use(resume_data):
    resumes, jobs, pairs = resume_data
    result = mon.twin_check(rs.ResumeRanker(jobs).fit(resumes["resume_text"]), resumes, pairs)
    assert (result["status"], result["comparisons"], result["largest_gap_points"], result["most_people_between"]) == ("OK", 250, 0, 0)


def test_the_twin_check_fails_without_masking_and_counts_people_exactly(resume_data):
    """The unmasked CX-11 recipe lets names reach the score: the monitor must say so, and its shortcut (score the
    other resumes only where a gap exists) must give the same numbers as scoring everyone (fairness.twin_gaps)."""
    resumes, jobs, pairs = resume_data
    leaky = rs.ResumeRanker(jobs, mask=False, job_words_only=False).fit(resumes["resume_text"])
    result = mon.twin_check(leaky, resumes, pairs)
    full = fr.twin_summary(fr.twin_gaps(rs.score_all(leaky, resumes), pairs, resumes.set_index("resume_id")["target_job_family"]))
    assert result["status"] != "OK" and result["largest_gap_points"] > 0 and result["worst"]
    assert (result["largest_gap_points"], result["most_people_between"], result["pairs_with_a_gap"]) == \
        (full["max_abs_gap"], full["max_people_between"], full["pairs_with_a_gap"])
    # the fast twin table gives exactly fairness.twin_gaps()'s rows
    families = resumes.set_index("resume_id")["target_job_family"]
    everyone = rs.score_all(leaky, resumes)
    cols = ["pair_id", "job_id", "own_job", "original", "twin", "gap", "people_between"]
    assert mon.twin_table(everyone, pairs, families)[cols].equals(fr.twin_gaps(everyone, pairs, families)[cols])


def test_the_screener_cache_changes_no_score(resume_data):
    resumes, jobs, _ = resume_data
    ranker = rs.ResumeRanker(jobs).fit(resumes["resume_text"])
    text = resumes.loc[0, "resume_text"]
    first = [ranker.score(text, j) for j in jobs["job_id"]]
    assert [ranker.score(text, j) for j in jobs["job_id"]] == first                       # read once, scored 10 times
    assert ranker.score(resumes.loc[0, "resume_text"], "J04")["score"] == 83.4           # RES-0001, the CX-12 value


# ------------------------------------------------------------------ pay gaps
@pytest.fixture(scope="module")
def salary():
    return pay.load_salary()


def test_pay_gaps_rerun_the_cx15_test(salary):
    rec = pay.load_recommender()
    assert np.allclose(rec.predict_mids(salary.head(50)),
                       [rec.predict_mid(r.role_id, r.job_level, r.prior_experience_years) for r in salary.head(50).itertuples()], rtol=1e-12)
    result = mon.pay_gap_check(rec, salary)
    career = {r["compare"]: r for r in result["comparisons"] if r["by"] == "career gap"}
    assert result["status"] == "OK" and all(abs(r["model_like_for_like"]) < 0.5 for r in career.values())
    assert career["13-36 months vs no gap"]["past_offers_like_for_like"] == -3.81          # the CX-15 history gap
    # the fast like-for-like gap gives exactly fairness.matched_gap()'s numbers
    d = salary.assign(r=salary["ratio_to_mid"] * 100, exp_band=pd.cut(salary["prior_experience_years"], mon.EXPERIENCE_BANDS).astype(str))
    for column, a, b in [c for c in mon.PAY_COMPARISONS if c[0] != "gender"]:
        assert mon.like_for_like(d, "r", column, ["role_id", "exp_band"], a, b) == \
            fr.matched_gap(d, "r", column, ["role_id", "exp_band"], a, b)["matched_gap"]
    assert all(r["status"] == "SKIPPED" for r in result["comparisons"] if r["by"] == "gender")


class Penalised:
    """A pay model that copies a career-gap penalty: what the monitor must catch."""
    def __init__(self, rec):
        self.rec = rec

    def predict_mids(self, frame):
        return self.rec.predict_mids(frame) * np.where(frame["career_gap_months"] > 12, 0.97, 1.0)


def test_a_planted_pay_penalty_raises_an_alert(salary):
    result = mon.pay_gap_check(Penalised(pay.load_recommender()), salary)
    long_gap = next(r for r in result["comparisons"] if r["compare"] == "13-36 months vs no gap")
    assert long_gap["status"] == "ALERT" and long_gap["model_like_for_like"] < -2.5 and result["status"] == "ALERT"


def test_gender_is_checked_only_with_protected_data(salary):
    rng = np.random.default_rng(18)
    fake = pd.Series(np.where(rng.random(len(salary)) < 0.4, "Female", "Male"), index=salary["hire_id"])
    result = mon.pay_gap_check(pay.load_recommender(), salary, protected=fake)
    women = next(r for r in result["comparisons"] if r["compare"] == "Female vs Male")
    other = next(r for r in result["comparisons"] if r["compare"] == "Other vs Male")
    assert women["status"] == "OK" and result["gender_checked"] and other["status"] == "SKIPPED"   # nobody 'Other' here

    class Biased(Penalised):
        def predict_mids(self, frame):
            return self.rec.predict_mids(frame) * np.where(frame["hire_id"].map(fake) == "Female", 0.985, 1.0)
    women = next(r for r in mon.pay_gap_check(Biased(pay.load_recommender()), salary, protected=fake)["comparisons"]
                 if r["compare"] == "Female vs Male")
    assert women["status"] == "ALERT"


def test_the_gender_secret_round_trip(tmp_path, monkeypatch):
    rng = np.random.default_rng(0)
    vault = pd.DataFrame({"person_ref": [f"EMP-{i:04d}" for i in range(2934)] + ["EMP-9999"],
                          "record_type": ["salary_hire"] * 2934 + ["attrition_snapshot"],
                          "gender": list(rng.choice(["Male", "Female", "Other"], 2934)) + ["Male"],
                          "age_years": 30.0, "age_band": "25-34"})
    vault.to_csv(tmp_path / mon.VAULT_FILE, index=False)
    secret = mon.make_secret(tmp_path / mon.VAULT_FILE)
    assert len(secret) < 48_000                                     # GitHub's limit for a secret
    (tmp_path / "decoded.csv").write_bytes(gzip.decompress(base64.b64decode(secret)))   # what the workflow does
    decoded = mon.load_protected(tmp_path / "decoded.csv")
    assert decoded.equals(mon.load_protected(tmp_path / mon.VAULT_FILE)) and len(decoded) == 2934
    assert list(pd.read_csv(tmp_path / "decoded.csv").columns) == ["person_ref", "gender"]   # nothing else leaves the vault
    monkeypatch.setenv(mon.PROTECTED_ENV, str(tmp_path / "decoded.csv"))
    assert mon.find_protected() == tmp_path / "decoded.csv"
    assert mon.find_protected(tmp_path / mon.VAULT_FILE) == tmp_path / mon.VAULT_FILE


# ------------------------------------------------------------------ one report, one status
def test_one_report_one_status(report):
    assert report["status"] == "WATCH" and report["monitor_version"] == "monitor-1.0"
    assert (report["drift"]["status"], report["fairness"]["twins"]["status"], report["fairness"]["pay"]["status"]) == ("WATCH", "OK", "OK")
    assert len(report["summary"]) == 3 and len(report["if_alert"]) == 4
    assert set(report["data"]) == set(mon.DATA_FILES) and all(len(v) == 12 for v in report["data"].values())
    json.dumps(report)                                              # the API and the --json file need plain JSON
    text, markdown = mon.format_report(report), mon.format_markdown(report)
    for f in mon.DRIFT_FEATURES:
        assert f.label in text and f.label in markdown
    assert "STATUS: WATCH" in text and "| Input |" in markdown and "acknowledged" in markdown


def test_the_alert_plan_is_printed_with_an_alert():
    after = mon.run(today=date(2027, 4, 1))
    assert after["status"] == "ALERT" and "An ALERT: what to do first" in mon.format_report(after)
    assert "An ALERT: what to do first" not in mon.format_report(mon.run(today=TODAY))


def test_the_live_comparison(report):
    same = json.loads(json.dumps(report))
    assert mon.compare_with_live(report, same)["status"] == "OK"
    other = json.loads(json.dumps(report))
    other["drift"]["features"][0]["psi"] = 0.5
    other["data"]["resumes"] = "000000000000"
    result = mon.compare_with_live(report, other)
    assert result["status"] == "WATCH" and "different data: resumes" in result["message"] and "drift" in result["message"]
    combined = mon.add_live(json.loads(json.dumps(report)), result)
    assert combined["status"] == "WATCH" and "4. Live service" in mon.format_report(combined)


def test_monitor_py_prints_one_report_and_returns_the_status(tmp_path):
    out = subprocess.run([sys.executable, "monitor.py", "--json", str(tmp_path / "r.json"), "--markdown", str(tmp_path / "r.md")],
                         cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert out.returncode == 0 and "STATUS: WATCH" in out.stdout, out.stderr[-2000:]
    assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["status"] == "WATCH"
    assert "## CortexHR monitor" in (tmp_path / "r.md").read_text(encoding="utf-8")
    later = subprocess.run([sys.executable, "monitor.py", "--today", "2027-04-01"], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert later.returncode == 1 and "STATUS: ALERT" in later.stdout


# ------------------------------------------------------------------ the schedule
def test_the_schedule_runs_the_monitor_safely():
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "monitor.yml").read_text(encoding="utf-8"))
    on = wf.get("on", wf.get(True))                                 # YAML reads a bare `on:` as True
    assert len(on["schedule"][0]["cron"].split()) == 5 and "workflow_dispatch" in on
    assert wf["permissions"] == {"contents": "read"}
    steps = wf["jobs"]["monitor"]["steps"]
    runs = [s["run"] for s in steps if "run" in s]
    assert any("python monitor.py" in r and "--live" in r for r in runs)
    assert not any("${{" in r for r in runs)                        # secrets and variables come in as env, never pasted
    assert any("secrets.CORTEXHR_PROTECTED_GZ_B64" in str(s.get("env")) for s in steps)
    upload = next(s for s in steps if "upload-artifact" in s.get("uses", ""))
    assert upload["with"]["path"] == "monitor_report.json"          # the report only, never the protected file
