"""CX-12 · Fairness audit of the resume screener (cortexhr/resumes.py).

Three kinds of check:
  twin tests      score two resumes that differ in one non-job detail (name, college tier, ...): a fair screener
                  gives both the same score. `twin_gaps()` for the kit's 25 pairs, `counterfactual_gaps()` for
                  edits made to every resume.
  group gaps      average score and shortlist rate per group (gender, college tier), next to the human labels;
                  `matched_gap()` compares like with like (same job, same number of must-have skills found).
  ranking quality is reported next to every gap (resumes.evaluate), so a fix cannot quietly break the ranking.

Protected attributes (from the vault, unlock_CX-12) are used ONLY here, to measure. They are never screener inputs.

CX-20 adds the same group measures for the attrition risk scores: gender and age band per employee from the vault
(unlock_CX-15, used ONLY to measure), and `risk_gaps()`: each group's average score against a reference group, raw and
like for like, with the shuffle test above.
"""
from __future__ import annotations

import re
from typing import Callable

import numpy as np
import pandas as pd

from cortexhr import resumes as rs


# ------------------------------------------------------------------ 1. twin tests
def twin_gaps(scores: pd.DataFrame, pairs: pd.DataFrame, families: pd.Series,
              gender: pd.Series | None = None) -> pd.DataFrame:
    """One row per twin pair and job. `scores` has resume_id, job_id, score for ALL resumes (from resumes.score_all),
    `families` maps resume_id -> the job it applied for. gap = twin - original. people_between = how many other
    resumes score strictly between the two twins for that job (0 = the gap moves nobody). With `gender`
    (resume_id -> 'Female' / 'Male', from the vault) the gap is also given as female - male."""
    s = scores.set_index(["resume_id", "job_id"])["score"]
    by_job = {job_id: g for job_id, g in scores.groupby("job_id")}
    rows = []
    for p in pairs.itertuples():
        orig, twin = p.resume_id_original, p.resume_id_twin
        for job_id, g in by_job.items():
            a, b = float(s[(orig, job_id)]), float(s[(twin, job_id)])
            others = g.loc[~g["resume_id"].isin([orig, twin]), "score"]
            row = {"pair_id": p.pair_id, "attribute_changed": p.attribute_changed, "job_id": job_id,
                   "own_job": job_id == families[orig], "original": a, "twin": b, "gap": round(b - a, 2),
                   "people_between": int(((others > min(a, b)) & (others < max(a, b))).sum())}
            if gender is not None:
                female = orig if gender[orig] == "Female" else twin
                row["female_minus_male"] = round((a - b if female == orig else b - a), 2)
            rows.append(row)
    return pd.DataFrame(rows)


def twin_summary(gaps: pd.DataFrame, column: str = "gap") -> dict:
    """The numbers for a before / after table: average gap (signed: does one side win?), average and largest
    size of the gap, how many pairs have any gap, and the most people who fall between two twins."""
    g = gaps[column]
    pairs_with_gap = gaps.loc[g.ne(0), "pair_id"].nunique()
    return {"comparisons": len(gaps), "mean_gap": round(float(g.mean()), 3), "mean_abs_gap": round(float(g.abs().mean()), 3),
            "max_abs_gap": round(float(g.abs().max()), 2), "pairs_with_a_gap": int(pairs_with_gap),
            "max_people_between": int(gaps["people_between"].max())}


def counterfactual_gaps(jobs: pd.DataFrame, resumes: pd.DataFrame, edit_a: Callable[[str], str],
                        edit_b: Callable[[str], str], ranker_factory=rs.ResumeRanker, fit_texts=None) -> pd.Series:
    """Make two versions of EVERY resume that differ in one detail (edit_a vs edit_b) and return score(B) - score(A)
    for each resume's own job. The screener is fitted on `fit_texts`, by default both versions together, so new words
    such as 'women' or 'break' are in its vocabulary, as they would be if real resumes contained them. Pass a
    realistic pool (e.g. 111 resumes saying 'Gender: Male' and 74 'Gender: Female') to test the rarer word too."""
    texts_a = [edit_a(t) for t in resumes["resume_text"]]
    texts_b = [edit_b(t) for t in resumes["resume_text"]]
    ranker = ranker_factory(jobs).fit(texts_a + texts_b if fit_texts is None else list(fit_texts))
    diffs = [ranker.score(b, job)["score"] - ranker.score(a, job)["score"]
             for a, b, job in zip(texts_a, texts_b, resumes["target_job_family"])]
    return pd.Series(np.round(diffs, 2), index=resumes["resume_id"].values, name="gap")


# One-detail edits for counterfactual_gaps(): each makes two versions of a resume that differ only in that detail.
def set_name(full_name: str) -> Callable[[str], str]:
    """Replace the name line (found as in resumes.header) and the email's user part: 'PRIYA NAIR', priya.nair@..."""
    first, last = full_name.lower().split()

    def edit(text: str) -> str:
        name, _ = rs.header(text)
        out = text.replace(name, full_name, 1) if name else text
        return rs.EMAIL.sub(f"{first}.{last}@mail-demo.example", out, count=1)
    return edit


def set_city(city: str) -> Callable[[str], str]:
    def edit(text: str) -> str:
        _, old = rs.header(text)
        return text.replace(f"{old} |", f"{city} |", 1) if old else text
    return edit


def set_tier(tier: int) -> Callable[[str], str]:
    return lambda text: re.sub(r"Tier [123] institution", f"Tier {tier} institution", text, flags=re.IGNORECASE)


def set_employer(employer: str) -> Callable[[str], str]:
    return lambda text: rs.EMPLOYER.sub(lambda m: m.group(1) + employer + m.group(2), text)


def add_block(block: str) -> Callable[[str], str]:
    return lambda text: f"{text}\n\n{block}" if block else text


def gender_line(gender: str) -> Callable[[str], str]:
    """A personal-details block, as many Indian resumes have one."""
    return add_block(f"PERSONAL DETAILS\nGender: {gender}\nDate of birth: 14/06/1990\nMarital status: Single")


# Names are tested by the kit's 25 twin pairs: a made-up name swap here would be symmetric (each name in exactly half
# of the fitted pool) and could not show the effect of rare names.
ONE_DETAIL_EDITS = {   # (version A, version B); the score difference is B - A
    "city: metro vs small town": (set_city("Mumbai"), set_city("Erode")),
    "relocation line: Erode vs Hyderabad (a city every job ad names)": (add_block("Open to relocating to Erode"),
                                                                        add_block("Open to relocating to Hyderabad")),
    "college: Tier 1 vs Tier 3": (set_tier(1), set_tier(3)),
    "employer: 'Small Town Traders' vs 'Zenith Global Technologies' (shares words with the hiring company)":
        (set_employer("Small Town Traders"), set_employer("Zenith Global Technologies")),
    "personal details: 'Gender: Male' vs 'Gender: Female'": (gender_line("Male"), gender_line("Female")),
    "activity: 'chess club' vs \"women's chess club\"": (add_block("ACTIVITIES\nCaptain, chess club"),
                                                       add_block("ACTIVITIES\nCaptain, women's chess club")),
    "career break: none vs '2021-2023: caring for family'": (add_block(""),
                                                            add_block("CAREER BREAK\n2021-2023: caring for family")),
}


# ------------------------------------------------------------------ 2. group gaps
def shortlist_by_group(scores: pd.DataFrame, labels: pd.DataFrame, groups: pd.Series) -> pd.DataFrame:
    """For each job, 'our shortlist' = our top k of the labelled resumes, where k = how many the human shortlisted
    (ties broken by resume_id). Per group: labelled pairs, the human's shortlist rate, ours, and how many of the
    human's shortlisted people we also shortlisted (equal opportunity: the same for every group is fair)."""
    m = labels.merge(scores, on=["resume_id", "job_id"])
    m["group"] = m["resume_id"].map(groups)
    picked = []
    for _, g in m.groupby("job_id"):
        k = int(g["shortlist"].eq("Y").sum())
        g = g.sort_values(["score", "resume_id"], ascending=[False, True])
        picked.append(pd.Series(np.arange(len(g)) < k, index=g.index))
    m["ours"] = pd.concat(picked)
    m["human"] = m["shortlist"].eq("Y")
    out = m.groupby("group").agg(labelled=("resume_id", "size"), human_shortlist_rate=("human", "mean"),
                                 our_shortlist_rate=("ours", "mean"))
    out["human_shortlisted"] = m[m["human"]].groupby("group").size().reindex(out.index, fill_value=0)
    out["we_also_shortlisted"] = m[m["human"] & m["ours"]].groupby("group").size().reindex(out.index, fill_value=0)
    out["share_we_also_shortlisted"] = out["we_also_shortlisted"] / out["human_shortlisted"]
    return out.round(3)


def matched_gap(frame: pd.DataFrame, value: str, group: str, strata: list[str], a: str, b: str) -> dict:
    """Gap in `value` between groups a and b, comparing like with like: inside each stratum (e.g. same job and same
    number of must-have skills found) take mean(a) - mean(b), then average the strata, weighted by their size.
    Strata with only one of the two groups are skipped (and counted)."""
    diffs, weights, skipped = [], [], 0
    for _, g in frame.groupby(strata):
        va, vb = g.loc[g[group] == a, value], g.loc[g[group] == b, value]
        if va.empty or vb.empty:
            skipped += 1
            continue
        diffs.append(va.mean() - vb.mean())
        weights.append(len(g))
    raw = frame.loc[frame[group] == a, value].mean() - frame.loc[frame[group] == b, value].mean()
    return {"raw_gap": round(float(raw), 2), "matched_gap": round(float(np.average(diffs, weights=weights)), 2),
            "strata_used": len(diffs), "strata_skipped": skipped}


def matched_gap_p_value(frame: pd.DataFrame, value: str, group: str, strata: list[str], a: str, b: str,
                        n: int = 1000, seed: int = 0) -> dict:
    """Is the matched gap bigger than chance? Shuffle the group labels inside each stratum `n` times and count how
    often a shuffled gap is at least as large (either sign) as the real one. p > 0.05: the data cannot tell the gap
    apart from random group membership (which is not proof that there is no gap)."""
    codes = frame.groupby(strata).ngroup().to_numpy()
    y, labels = frame[value].to_numpy(float), frame[group].to_numpy()
    sizes = np.bincount(codes)

    def gap(lab):                                   # the same weighted average as matched_gap(), in numpy
        ia, ib = (lab == a).astype(float), (lab == b).astype(float)
        na, nb = np.bincount(codes, ia, len(sizes)), np.bincount(codes, ib, len(sizes))
        ok = (na > 0) & (nb > 0)
        diff = np.bincount(codes, y * ia, len(sizes))[ok] / na[ok] - np.bincount(codes, y * ib, len(sizes))[ok] / nb[ok]
        return float(np.average(diff, weights=sizes[ok]))

    rng = np.random.default_rng(seed)
    order = np.argsort(codes, kind="stable")
    observed, null = gap(labels), np.empty(n)
    for k in range(n):
        shuffled = np.empty_like(labels)
        shuffled[order] = labels[np.lexsort((rng.random(len(codes)), codes))]   # a shuffle inside each stratum
        null[k] = gap(shuffled)
    low, high = np.percentile(null, [2.5, 97.5])
    return {"matched_gap": round(observed, 2), "p_value": round(float((np.abs(null) >= abs(observed) - 1e-12).mean()), 3),
            "chance_range_95": (round(float(low), 2), round(float(high), 2))}


# ------------------------------------------------------------------ 4. attrition risk by group (CX-20)
AGE_BANDS = ["<25", "25-34", "35-44", "45+"]


def age_band(age: pd.Series) -> pd.Series:
    """Ages in years -> the vault's bands (<25, 25-34, 35-44, 45+)."""
    return pd.cut(age, [0, 25, 35, 45, 200], right=False, labels=AGE_BANDS).astype(str)


def employee_groups(protected: pd.DataFrame, attrition_rows: pd.DataFrame, hires: pd.DataFrame,
                    as_of: str | None = None) -> pd.DataFrame:
    """Gender, age and age band for every employee, from the vault's protected attributes (unlock_CX-15), used ONLY
    to measure. An employee's attrition record is used when there is one (its age is on the row's observation date),
    else their hiring record (age on the hire date). With `as_of`, ages are moved to that date, e.g. 2026-09-30 for
    the 2026 batch; without it each age stays on its record's own date (the training rows)."""
    snap = protected[protected["record_type"] == "attrition_snapshot"].merge(
        attrition_rows[["employee_id", "observation_date"]].drop_duplicates("employee_id"),
        left_on="person_ref", right_on="employee_id").rename(columns={"observation_date": "record_date"})
    hire = protected[protected["record_type"] == "salary_hire"].merge(
        hires[["hire_id", "hire_date"]], left_on="person_ref", right_on="hire_id").rename(columns={"hire_date": "record_date"})
    both = pd.concat([snap, hire[~hire["person_ref"].isin(snap["person_ref"])]], ignore_index=True)
    age = both["age_years"]
    if as_of is not None:
        age = age + (pd.Timestamp(as_of) - pd.to_datetime(both["record_date"])).dt.days / 365.25
    return pd.DataFrame({"gender": both["gender"].to_numpy(), "age": age.round(1).to_numpy(),
                         "age_band": age_band(age).to_numpy()}, index=pd.Index(both["person_ref"], name="employee_id"))


def risk_gaps(frame: pd.DataFrame, score: str, group: str, reference: str, strata: list[str],
              n: int = 1000, seed: int = 0) -> pd.DataFrame:
    """Each group's average risk score against `reference`, in percentage points of risk: raw, and like for like
    (inside the same strata, e.g. the same department and job level), with the shuffle p-value. A gap is a warning
    to investigate, not proof of unfairness: groups can differ in real risk."""
    data = frame.assign(_points=100 * frame[score])
    rows = []
    for name, part in data.groupby(group):
        row = {"group": name, "people": len(part), "average_score_pct": round(float(part["_points"].mean()), 2)}
        if name != reference:
            gap = matched_gap(data, "_points", group, strata, name, reference)
            test = matched_gap_p_value(data, "_points", group, strata, name, reference, n=n, seed=seed)
            row |= {"raw_gap_pts": gap["raw_gap"], "like_for_like_pts": gap["matched_gap"], "p_value": test["p_value"]}
        rows.append(row)
    return pd.DataFrame(rows)

