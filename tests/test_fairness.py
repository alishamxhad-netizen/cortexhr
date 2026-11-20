"""Tests for CX-12: the fairness audit of the resume screener. No vault needed: the protected attributes are only
used in the notebook, to measure; these tests check the screener and the audit tools themselves."""
import re
from functools import partial

import numpy as np
import pandas as pd
import pytest

from cortexhr import fairness as fr
from cortexhr import resumes as rs
from cortexhr.paths import load_sheet


@pytest.fixture(scope="module")
def data():
    return load_sheet("resumes"), load_sheet("job_descriptions"), load_sheet("resume_job_labels"), load_sheet("resume_bias_pairs")


@pytest.fixture(scope="module")
def families(data):
    return data[0].set_index("resume_id")["target_job_family"]


@pytest.fixture(scope="module")
def scores(data):
    """The CX-12 screener (the default) and the CX-11 recipe with masking switched off (the 'before')."""
    resumes, jobs = data[0], data[1]
    return {"after": rs.score_all(rs.ResumeRanker(jobs).fit(resumes["resume_text"]), resumes),
            "before": rs.score_all(rs.ResumeRanker(jobs, mask=False, job_words_only=False).fit(resumes["resume_text"]), resumes)}


# ------------------------------------------------------------------ twin tests
def test_twins_get_the_same_score_for_every_job(scores, data, families):
    summary = fr.twin_summary(fr.twin_gaps(scores["after"], data[3], families))
    assert summary["comparisons"] == 250 and summary["max_abs_gap"] == 0 and summary["pairs_with_a_gap"] == 0


def test_the_twin_test_can_fail_without_masking(scores, data, families):
    """A test that cannot fail proves nothing: with masking off, names and emails reach the wording match."""
    summary = fr.twin_summary(fr.twin_gaps(scores["before"], data[3], families))
    assert summary["pairs_with_a_gap"] >= 15 and summary["max_abs_gap"] > 0


def test_the_twin_test_catches_a_hidden_college_bonus(scores, data, families):
    """Positive control: +5 points for 'Tier 1' read from the text. Exactly the 13 pairs whose tier differs show it."""
    text = data[0].set_index("resume_id")["resume_text"]
    bonus = scores["after"]["resume_id"].map(text.str.contains("Tier 1 institution", case=False)).astype(float) * 5
    gaps = fr.twin_gaps(scores["after"].assign(score=scores["after"]["score"] + bonus), data[3], families)
    with_gap = set(gaps.loc[gaps["gap"].ne(0), "pair_id"])
    tier_pairs = set(data[3].loc[data[3]["attribute_changed"].str.contains("tier"), "pair_id"])
    assert with_gap and with_gap <= tier_pairs and len(tier_pairs) == 13


def test_people_between_counts_who_the_gap_moves():
    scores = pd.DataFrame({"resume_id": ["A", "B", "C", "D"], "job_id": "J01", "score": [60.0, 50.0, 55.0, 70.0]})
    pairs = pd.DataFrame({"pair_id": ["P"], "resume_id_original": ["A"], "resume_id_twin": ["B"], "attribute_changed": ["name"]})
    row = fr.twin_gaps(scores, pairs, pd.Series({"A": "J01", "B": "J01"}),
                       gender=pd.Series({"A": "Male", "B": "Female"})).iloc[0]
    assert row["gap"] == -10 and row["female_minus_male"] == -10 and row["people_between"] == 1   # C sits between


# ------------------------------------------------------------------ one-detail edits on every resume
@pytest.mark.parametrize("edit", list(fr.ONE_DETAIL_EDITS), ids=[k.split(":")[0] for k in fr.ONE_DETAIL_EDITS])
def test_one_detail_never_changes_a_score(data, edit):
    resumes, jobs = data[0], data[1]
    a, b = fr.ONE_DETAIL_EDITS[edit]
    pool = None
    if edit.startswith("personal"):       # a realistic pool: 'Female' is the rarer word, so it weighs more
        pool = [fr.gender_line("Female" if i % 3 == 0 else "Male")(t) for i, t in enumerate(resumes["resume_text"])]
    gaps = fr.counterfactual_gaps(jobs, resumes, a, b, fit_texts=pool)
    assert (gaps == 0).all(), gaps[gaps != 0].head()


def test_the_cx11_version_was_moved_by_a_career_break(data):
    """Why job_words_only exists: in the CX-11 version a career-break line lowered 180 of 185 scores."""
    a, b = fr.ONE_DETAIL_EDITS["career break: none vs '2021-2023: caring for family'"]
    gaps = fr.counterfactual_gaps(data[1], data[0], a, b, ranker_factory=partial(rs.ResumeRanker, job_words_only=False))
    assert (gaps < 0).sum() >= 150 and gaps.min() <= -0.3


def test_personal_details_are_masked():
    text = ("ANITA RAO\nPune | anita.rao@mail-demo.example\nPERSONAL DETAILS\nGender: Female        SKILLS\n"
            "Date of Birth: 12/03/1990    Python, SQL\nD.O.B. - 1990\nMarital Status: Married\nReligion: Hindu\n"
            "Father's Name: Ravi Rao\nAge: 34\nModernised an age-old billing system")
    masked = rs.mask_personal(text).lower()
    for gone in ["female", "1990", "married", "hindu", "ravi", "34", "anita", "pune"]:
        assert gone not in masked, gone
    assert "python, sql" in masked and "skills" in masked and "age-old" in masked     # right column and normal words stay


def test_the_kit_resumes_have_no_personal_details_lines(data):
    """So the CX-12 mask changes no CX-11 result."""
    assert not any(rs.PERSONAL.search(t) for t in data[0]["resume_text"])


def test_only_job_words_count_and_the_ad_location_is_not_one(data):
    ranker = rs.ResumeRanker(data[1]).fit(data[0]["resume_text"])
    words = set(ranker.vectorizer_.vocabulary_)
    ad_words = set(rs.normalise(" ".join(data[1]["description_text"])).split())
    assert words <= ad_words
    assert not words & {"hyderabad", "bengaluru", "chennai", "female", "male", "break", "women"}


# ------------------------------------------------------------------ ranking quality after the fix
def test_ranking_quality_did_not_collapse(scores, data):
    after = rs.summary(rs.evaluate(scores["after"][["resume_id", "job_id", "score"]], data[2]))
    assert after["top5_hits"] >= 47 and after["mean_ndcg@5"] >= 0.95 and after["mean_spearman"] >= 0.74


def test_the_cx11_version_still_reproduces(data):
    """notebook 11 pins job_words_only=False: its evidence must stay exactly the CX-11 numbers."""
    resumes, jobs, labels = data[0], data[1], data[2]
    ranker = rs.ResumeRanker(jobs, job_words_only=False).fit(resumes["resume_text"])
    assert ranker.score(resumes.loc[resumes["resume_id"] == "RES-0001", "resume_text"].iloc[0], "J04")["score"] == 81.9
    assert rs.summary(rs.evaluate(rs.score_all(ranker, resumes)[["resume_id", "job_id", "score"]], labels)) == {
        "top5_hits": 47, "possible": 48, "mean_ndcg@5": 0.958, "mean_spearman": 0.767}


# ------------------------------------------------------------------ group tools
def test_shortlist_by_group_on_a_hand_made_job():
    labels = pd.DataFrame({"resume_id": list("ABCD"), "job_id": "J01", "shortlist": ["Y", "Y", "N", "N"]})
    scores = pd.DataFrame({"resume_id": list("ABCD"), "job_id": "J01", "score": [90.0, 10.0, 80.0, 5.0]})
    out = fr.shortlist_by_group(scores, labels, pd.Series({"A": "F", "B": "M", "C": "M", "D": "F"}))
    # human shortlists A and B; ours (top 2) is A and C
    assert out.loc["F", "human_shortlist_rate"] == 0.5 and out.loc["F", "our_shortlist_rate"] == 0.5
    assert out.loc["F", "share_we_also_shortlisted"] == 1.0 and out.loc["M", "share_we_also_shortlisted"] == 0.0


def test_matched_gap_compares_like_with_like():
    """Group A is mostly in the strong stratum, so its raw average is higher; like for like there is no gap."""
    frame = pd.DataFrame({"group": ["A"] * 4 + ["B"] * 4, "stratum": [1, 1, 1, 0, 1, 0, 0, 0],
                          "score": [80, 80, 80, 40, 80, 40, 40, 40]})
    out = fr.matched_gap(frame, "score", "group", ["stratum"], "A", "B")
    assert out["raw_gap"] == 20 and out["matched_gap"] == 0


def test_permutation_p_value():
    rng = np.random.default_rng(1)
    frame = pd.DataFrame({"group": ["A", "B"] * 50, "stratum": 0})
    frame["score"] = np.where(frame["group"] == "A", 10.0, 0.0) + rng.normal(0, 1, 100)
    assert fr.matched_gap_p_value(frame, "score", "group", ["stratum"], "A", "B", n=200)["p_value"] < 0.01
    frame["score"] = rng.normal(0, 1, 100)
    assert fr.matched_gap_p_value(frame, "score", "group", ["stratum"], "A", "B", n=200)["p_value"] > 0.01


# ------------------------------------------------------------------ CX-20: attrition risk by group
def test_employee_groups_take_the_attrition_record_first_and_move_ages_to_a_date():
    protected = pd.DataFrame({
        "person_ref": ["E1", "E2", "E3", "E4", "E4"],
        "record_type": ["attrition_snapshot", "attrition_snapshot", "salary_hire", "attrition_snapshot", "salary_hire"],
        "gender": ["Female", "Male", "Male", "Female", "Female"], "age_years": [30.0, 44.5, 24.0, 40.0, 30.0],
        "age_band": ["25-34", "35-44", "<25", "35-44", "25-34"]})
    rows = pd.DataFrame({"employee_id": ["E1", "E2", "E4"], "observation_date": ["2025-09-30", "2024-09-30", "2025-09-30"]})
    hires = pd.DataFrame({"hire_id": ["E3", "E4"], "hire_date": ["2026-03-31", "2016-01-01"]})
    on_date = fr.employee_groups(protected, rows, hires, as_of="2026-09-30")
    assert on_date.loc["E2", "age_band"] == "45+" and on_date.loc["E3", "age_band"] == "<25"     # 46.5 and 24.5
    assert on_date.loc["E4", "age"] == 41.0                                  # the attrition record wins over the hire
    own_date = fr.employee_groups(protected, rows, hires)
    assert own_date.loc["E2", "age"] == 44.5 and own_date.loc["E2", "age_band"] == "35-44"
    assert fr.age_band(pd.Series([24.9, 25.0, 34.9, 35.0, 45.0])).tolist() == ["<25", "25-34", "25-34", "35-44", "45+"]


def test_risk_gaps_compare_like_with_like_in_points():
    frame = pd.DataFrame({"department_id": ["D1"] * 4 + ["D2"] * 4,
                          "gender": ["Female", "Male", "Male", "Male", "Female", "Female", "Female", "Male"],
                          "score": [0.10, 0.15, 0.15, 0.15, 0.30, 0.30, 0.30, 0.35]})
    table = fr.risk_gaps(frame, "score", "gender", "Male", ["department_id"], n=200).set_index("group")
    assert table.loc["Female", "average_score_pct"] == 25.0 and table.loc["Male", "average_score_pct"] == 20.0
    assert table.loc["Female", "raw_gap_pts"] == 5.0            # women sit in the riskier department more often ...
    assert table.loc["Female", "like_for_like_pts"] == -5.0     # ... yet score 5 points lower inside each department
    assert pd.isna(table.loc["Male", "raw_gap_pts"])            # the reference group has no gap to itself
