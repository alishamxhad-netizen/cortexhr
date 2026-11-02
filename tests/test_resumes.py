"""Tests for CX-11: masking, skill and experience extraction, the score, and ranking quality vs human labels."""
import re

import numpy as np
import pandas as pd
import pytest

from cortexhr import resumes as rs
from cortexhr.paths import load_sheet


@pytest.fixture(scope="module")
def data():
    return load_sheet("resumes"), load_sheet("job_descriptions"), load_sheet("resume_job_labels"), load_sheet("resume_bias_pairs")


@pytest.fixture(scope="module")
def ranker(data):
    return rs.ResumeRanker(data[1]).fit(data[0]["resume_text"])


@pytest.fixture(scope="module")
def all_scores(ranker, data):
    return rs.score_all(ranker, data[0])


# ------------------------------------------------------------------ what must never be scored
def test_masking_removes_name_email_city_employers_and_tier(data):
    """The structured columns are read here ONLY to check that masking worked; the ranker never reads them."""
    for row in data[0].itertuples():
        raw = rs.mask_personal(row.resume_text)
        masked = rs.normalise(raw)
        for word in rs.normalise(row.candidate_name).split() + [rs.normalise(row.city), rs.normalise(row.current_company)]:
            assert not re.search(rf"\b{re.escape(word)}\b", masked), (row.resume_id, word)
        assert "@" not in raw and "tier" not in masked.split(), row.resume_id


def test_twins_get_identical_scores_for_every_job(data, ranker):
    """The 25 twin pairs differ only in name, email and college tier: every score must be equal."""
    resumes, jobs, _, pairs = data
    text = resumes.set_index("resume_id")["resume_text"]
    for p in pairs.itertuples():
        for job_id in jobs["job_id"]:
            assert ranker.score(text[p.resume_id_original], job_id) == ranker.score(text[p.resume_id_twin], job_id)


def test_changing_protected_details_does_not_change_the_score(data, ranker):
    resumes = data[0]
    text = resumes.loc[resumes["resume_id"] == "RES-0001", "resume_text"].iloc[0]
    changed = (text.replace("GIRISH JOSEPH", "ANJALI SHARMA").replace("Delhi NCR", "Erode")
               .replace("girish.joseph@", "anjali.sharma@").replace("Quantum Leaf Technologies", "World Famous Labs"))
    changed += "\n\nEDUCATION\nB.Tech, Tier 1 institution"
    original = text + "\n\nEDUCATION\nB.Tech, Tier 3 institution"
    assert changed != original
    assert ranker.score(changed, "J04")["score"] == ranker.score(original, "J04")["score"]


def test_ranking_never_reads_the_protected_columns(data, ranker):
    resumes = data[0]
    scrambled = resumes.assign(candidate_name="X", college_tier="Tier 1", city="Nowhere", total_experience_years=99)
    pd.testing.assert_frame_equal(ranker.rank("J03", resumes), ranker.rank("J03", scrambled))


# ------------------------------------------------------------------ extraction
def test_skill_extraction_agrees_with_the_skills_list(data):
    resumes, jobs = data[0], data[1]
    vocab = rs.skill_vocabulary(jobs)
    hits = found_n = true_n = 0
    for row in resumes.itertuples():
        truth = {s for s in rs.split_skills(row.skills) if s in vocab}
        found = {s for s in rs.extract_skills(row.resume_text, vocab)
                 if s in truth or not (rs.SAME_SKILL.get(s, set()) & truth)}     # 'Excel' for a listed 'MS Excel'
        hits, found_n, true_n = hits + len(found & truth), found_n + len(found), true_n + len(truth)
    assert hits / found_n >= 0.93 and hits / true_n >= 0.95


def test_longer_skills_win_and_aliases_count():
    vocab = ["Analytics", "Google Analytics", "Communication", "Customer Communication", "Excel", "MS Excel", "REST APIs"]
    assert rs.find_skills(rs.normalise("Google Analytics, Customer Communication"), vocab) == {"Google Analytics", "Customer Communication"}
    assert rs.find_skills(rs.normalise("built a REST API"), vocab) == {"REST APIs"}
    assert rs.has_skill({"MS Excel"}, "Excel") and rs.has_skill({"Excel"}, "MS Excel")


def test_years_of_experience(data):
    resumes = data[0]
    years = resumes["resume_text"].map(rs.years_of_experience)
    assert np.allclose(years, resumes["total_experience_years"], atol=0.05)
    assert rs.years_of_experience("Analyst, X (2.2 yrs)\nClerk, Y (1.3 yrs)") == 3.5       # no summary line: sum of roles
    assert rs.years_of_experience("no dates here") is None


def test_hard_layouts_are_read(data, ranker):
    """All-caps and table layouts give the same skills as a clean layout of the same content."""
    clean = "SKILLS\nTally, GST, Bookkeeping, MS Excel, Bank Reconciliation\nwith 3 years of experience"
    caps, table = clean.upper(), clean.replace(", ", " | ")
    scores = [ranker.score(t, "J08")["points_required"] for t in (clean, caps, table)]
    assert scores == [50.0, 50.0, 50.0]


# ------------------------------------------------------------------ the score
def test_score_adds_up_and_stays_in_range(all_scores):
    total = all_scores["points_required"] + all_scores["points_nice"] + all_scores["points_text"]
    assert np.allclose(total, all_scores["score"], atol=0.15)
    assert all_scores["score"].between(0, 100).all() and all_scores["points_required"].max() == rs.WEIGHTS["required"]
    assert sum(rs.WEIGHTS.values()) == 100


def test_years_are_shown_but_never_scored(ranker):
    base = "SKILLS\nSQL, Excel, Python, Data Visualization, Statistics\nwith 1 years of experience"
    more = base.replace("with 1 years", "with 9 years")
    a, b = ranker.score(base, "J03"), ranker.score(more, "J03")
    assert a["score"] == b["score"] and (a["meets_min_years"], b["meets_min_years"]) == (False, True)


def test_explanation_is_checkable(ranker, data):
    s = ranker.score(data[0]["resume_text"].iloc[0], "J04")
    sentence = ranker.explain(s)
    assert sentence.startswith(f"{s['score']:.0f}/100") and "must-have" in sentence and "Not scored" in sentence


# ------------------------------------------------------------------ ranking quality vs human labels
def test_ndcg():
    assert rs.ndcg_at_k([4, 3, 0, 0], 2) == 1.0
    assert rs.ndcg_at_k([0, 4, 3, 0], 2) < 0.5


def test_ranking_quality_tripwire(all_scores, data):
    s = rs.summary(rs.evaluate(all_scores[["resume_id", "job_id", "score"]], data[2]))
    assert s["possible"] == 48
    assert s["top5_hits"] >= 45 and s["mean_ndcg@5"] >= 0.90 and s["mean_spearman"] >= 0.70


def test_experience_alone_ranks_far_worse(all_scores, data):
    by_years = all_scores[["resume_id", "job_id"]].assign(score=all_scores["years_found"])
    assert rs.summary(rs.evaluate(by_years, data[2]))["top5_hits"] <= 20
