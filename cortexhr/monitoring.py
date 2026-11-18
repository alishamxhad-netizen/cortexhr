"""CX-18 · Watch the models: drift and fairness, checked on a schedule.

One run gives one report with one status. Three checks:
  drift      PSI (cortexhr_helpers.psi) between the rows the attrition model learned from (attrition_dataset) and
             the people it scores now (attrition_scoring_2026), for the 8 inputs the model leans on most, and how
             often each input is missing. PSI below 0.10 OK, 0.10 to 0.25 WATCH, above 0.25 ALERT.
  twins      the CX-12 twin test re-run on the screener in use: 25 pairs of resumes that differ only in name, email
             and college tier must get the same score for every job.
  pay gaps   the CX-15 gap test re-run on the pay-band model in use: its recommendation as a share of the band
             midpoint, like for like, by career gap (always) and by gender (only where the protected data is
             available: never in the repository or the live service).

The status is the worst check: OK < WATCH < ALERT. An ALERT that a person has investigated can be ACKNOWLEDGED, with
an owner, a reason, a review date and the evidence that must stay true. It then counts as WATCH until the review
date, while the evidence holds; it stays visible in every report.

`python monitor.py` (repository root) prints the report; GET /v1/monitoring serves the live service's own run.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import os
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from cortexhr import fairness as fr
from cortexhr import pay
from cortexhr import resumes as rs
from cortexhr.paths import DATA_DIR, ROOT, load_sheet
from cortexhr_helpers import group_gap, psi

MONITOR_VERSION = "monitor-1.0"
OK, WATCH, ALERT, SKIPPED = "OK", "WATCH", "ALERT", "SKIPPED"
LEVEL = {OK: 0, WATCH: 1, ALERT: 2}

PSI_WATCH, PSI_ALERT = 0.10, 0.25        # the kit's thresholds (the task and cortexhr_helpers.psi)
MISSING_WATCH_POINTS = 10.0              # an input missing 10+ percentage points more (or less) often: WATCH
TWIN_WATCH_POINTS = 1.0                  # twins should score the same; up to 1 point with nobody between: WATCH
PAY_WATCH, PAY_ALERT = 0.5, 1.0          # like-for-like gap in points of the band midpoint (history had -1.23 for women)
EXPERIENCE_BANDS = [-1, 1, 3, 6, 10, 15, 50]   # like for like = same role and same experience band (CX-15)


@dataclass(frozen=True)
class Feature:
    column: str
    label: str
    shap_share_2026: float      # % of the model's total |SHAP| on the 2026 batch: why it is among the 8 (notebook 18)


# The 8 columns of both files that the attrition model in use (attrition-v2) leans on most: 75% of its total |SHAP|
# on the 2026 batch. LightGBM's own importance (gain) picks the same 8.
DRIFT_FEATURES = (
    Feature("last_engagement_score", "Engagement survey score", 21.7),
    Feature("months_since_last_raise", "Months since the last raise", 12.2),
    Feature("manager_changes_12m", "Manager changes in 12 months", 10.3),
    Feature("tenure_months", "Tenure in months", 9.1),
    Feature("wfh_share_3m", "Work-from-home share (3 months)", 7.1),
    Feature("comp_ratio", "Pay against the role midpoint", 6.1),
    Feature("last_performance_rating", "Last performance rating", 5.1),
    Feature("commute_distance_km", "Commute in km", 3.5),
)


@dataclass(frozen=True)
class Acknowledgement:
    feature: str                    # the drift input it covers
    until: str                      # review date (ISO): after it the ALERT counts as an ALERT again
    owner: str
    reason: str
    max_psi_vs_last_year: float     # the evidence that must stay true: the same date one year earlier looks the same


ACKNOWLEDGED = (
    Acknowledgement(
        feature="months_since_last_raise", until="2027-03-31", owner="Shamshad Ali, model owner",
        reason=("Not a change in the workforce. Raises happen in April, and real rows taken on 30 September sit 5 months "
                "after them; the 2,000 synthetic history rows in the training data (2021-2025) do not follow that cycle "
                "(a median of 10 months, whatever month they were observed). Against the same date last year "
                "(30 Sep 2025, 389 real rows) the PSI is below 0.10. Review before the April 2027 raises: train v3 on "
                "real rows, or rebuild the history rows' raise dates from the April cycle."),
        max_psi_vs_last_year=PSI_WATCH),
)

# The 4-step plan for an ALERT (the CX-18 "think for yourself" question): printed with every ALERT.
ALERT_PLAN = (
    "Check the data first: is the change real? Look at the raw values, missing shares and units, and compare with "
    "the same date last year: a calendar or pipeline effect is not a workforce change.",
    "Measure the effect on the predictions: how much the model leans on the input now (its SHAP share), how the "
    "scores and risk bands moved, and how the model does on the latest people whose outcome is known.",
    "Decide with the owner (HR for the attrition model): fix the data or the reference, or retrain on recent data "
    "and compare old and new on the same people before switching. Until then, tell HR which reasons to read with care.",
    "Write the decision down (owner, reason, review date) as an acknowledgement or a CHANGELOG entry, then let the "
    "next scheduled run confirm the status.",
)


ENGINEERED = {"log_annual_fixed_pay": "annual_fixed_pay", "never_promoted": "months_since_last_promotion",
              "underpaid_and_overdue": "months_since_last_raise"}


def source_column(feature: str, columns) -> str:
    """The raw column a model input comes from: department_id_D04 -> department_id, missingindicator_x -> x,
    raise_overdue_band_... -> months_since_last_raise. hist_* inputs come from the monthly tables, not these files."""
    if feature.startswith("missingindicator_"):
        return feature[len("missingindicator_"):]
    if feature in columns:
        return feature
    if feature.startswith("raise_overdue_band"):
        return "months_since_last_raise"
    if feature in ENGINEERED:
        return ENGINEERED[feature]
    return next((c for c in columns if feature.startswith(c + "_")), feature)


def input_importance(rows: pd.DataFrame | None = None) -> pd.Series:
    """Each raw column's share (%) of the attrition model's total |SHAP| on `rows` (default: the 2026 batch), the
    model in use (attrition-v2). This is how the 8 drift inputs were chosen (notebook 18)."""
    from cortexhr import attrition as at
    from cortexhr import explain
    rows = load_sheet("attrition_scoring_2026") if rows is None else rows
    shap_df, _ = explain.shap_values(at.load_attrition("attrition-v2"), rows)
    mean_abs = shap_df.abs().mean()
    by_column = mean_abs.groupby(mean_abs.index.map(lambda f: source_column(f, list(rows.columns)))).sum()
    return (100 * by_column / by_column.sum()).sort_values(ascending=False)


def worst(statuses) -> str:
    counted = [s for s in statuses if s in LEVEL]
    return max(counted, key=LEVEL.get) if counted else OK


def psi_verdict(value: float) -> str:
    """The kit's thresholds: below 0.10 OK, 0.10 to 0.25 WATCH, above 0.25 ALERT."""
    return OK if value < PSI_WATCH else WATCH if value <= PSI_ALERT else ALERT


# ------------------------------------------------------------------ 1. drift
def same_date_last_year(reference: pd.DataFrame, current: pd.DataFrame) -> pd.DataFrame:
    """The reference rows observed exactly one year before the current batch (2025-09-30 for the 2026 batch)."""
    when = pd.to_datetime(current["observation_date"]).max() - pd.DateOffset(years=1)
    return reference[pd.to_datetime(reference["observation_date"]) == when]


def drift_check(reference: pd.DataFrame, current: pd.DataFrame, features=DRIFT_FEATURES,
                acknowledged=ACKNOWLEDGED, today: date | None = None) -> dict:
    """PSI, verdict and missing shares for each input; acknowledgements applied while their evidence holds."""
    today = today or datetime.now(timezone.utc).date()
    acks = {a.feature: a for a in acknowledged}
    last_year = same_date_last_year(reference, current)
    rows = []
    for f in features:
        ref, cur = reference[f.column], current[f.column]
        value = psi(ref.dropna(), cur.dropna())             # psi() needs numbers: missing values are compared separately
        miss_ref, miss_cur = 100 * ref.isna().mean(), 100 * cur.isna().mean()
        missing_change = miss_cur - miss_ref
        row = {"feature": f.column, "label": f.label, "model_share_pct": f.shap_share_2026, "psi": round(value, 3),
               "verdict": psi_verdict(value), "missing_reference_pct": round(miss_ref, 1),
               "missing_current_pct": round(miss_cur, 1),
               "missing_verdict": WATCH if abs(missing_change) > MISSING_WATCH_POINTS else OK,
               "mean_reference": round(float(ref.mean()), 3), "mean_current": round(float(cur.mean()), 3),
               "acknowledged": None}
        row["counts_as"] = row["verdict"]
        ack = acks.get(f.column)
        if ack and row["verdict"] == ALERT:
            evidence = psi(last_year[f.column].dropna(), cur.dropna()) if len(last_year) else None
            holds = (today <= date.fromisoformat(ack.until) and evidence is not None
                     and evidence < ack.max_psi_vs_last_year)
            row["acknowledged"] = {**asdict(ack), "psi_vs_last_year": None if evidence is None else round(evidence, 3),
                                   "holds": holds,
                                   "why_not": None if holds else ("past the review date" if today > date.fromisoformat(ack.until)
                                                                  else "the evidence no longer holds")}
            if holds:
                row["counts_as"] = WATCH
        rows.append(row)
    status = worst([r["counts_as"] for r in rows] + [r["missing_verdict"] for r in rows])
    when = pd.to_datetime(current["observation_date"]).max().date()
    obs = pd.to_datetime(reference["observation_date"])
    return {"status": status,
            "reference": f"attrition_dataset: {len(reference):,} rows the model learned from, observed {obs.min():%b %Y} to {obs.max():%b %Y}",
            "current": f"attrition_scoring_2026: {len(current):,} people scored on {when:%d %b %Y}",
            "same_date_last_year_rows": int(len(last_year)),
            "features": rows,
            "counts": {s: sum(r["verdict"] == s for r in rows) for s in (OK, WATCH, ALERT)}}


# ------------------------------------------------------------------ 2. twin resumes (CX-12)
def twin_table(scores: pd.DataFrame, pairs: pd.DataFrame, families: pd.Series) -> pd.DataFrame:
    """fairness.twin_gaps() in one pass over a resume x job table of scores (the same rows and numbers: a test
    compares them). It is ~10 times faster, which matters at start-up on a tenth of a CPU. A score missing from the
    table counts as nobody between."""
    table = scores.pivot(index="resume_id", columns="job_id", values="score")
    jobs = list(table.columns)
    values = table.to_numpy(float)
    where = {rid: i for i, rid in enumerate(table.index)}
    rows = []
    for p in pairs.itertuples():
        i, k = where[p.resume_id_original], where[p.resume_id_twin]
        a, b = values[i], values[k]
        low, high = np.minimum(a, b), np.maximum(a, b)
        others = np.delete(values, [i, k], axis=0)
        between = ((others > low) & (others < high)).sum(axis=0)
        for j, job in enumerate(jobs):
            rows.append({"pair_id": p.pair_id, "attribute_changed": p.attribute_changed, "job_id": job,
                         "own_job": job == families[p.resume_id_original], "original": a[j], "twin": b[j],
                         "gap": round(float(b[j] - a[j]), 2), "people_between": int(between[j])})
    return pd.DataFrame(rows)


def twin_check(ranker: rs.ResumeRanker | None = None, resumes: pd.DataFrame | None = None,
               pairs: pd.DataFrame | None = None) -> dict:
    """Score both resumes of every pair for all 10 jobs. Twins with the same score have nobody between them, so the
    other resumes are scored only for a job where some pair has a gap (then people_between is counted exactly)."""
    resumes = load_sheet("resumes") if resumes is None else resumes
    pairs = load_sheet("resume_bias_pairs") if pairs is None else pairs
    ranker = ranker or rs.ResumeRanker(load_sheet("job_descriptions")).fit(resumes["resume_text"])
    families = resumes.set_index("resume_id")["target_job_family"]
    twin_ids = set(pairs["resume_id_original"]) | set(pairs["resume_id_twin"])
    scores = rs.score_all(ranker, resumes[resumes["resume_id"].isin(twin_ids)])
    gaps = twin_table(scores, pairs, families)
    jobs_with_gaps = sorted(gaps.loc[gaps["gap"] != 0, "job_id"].unique())
    if jobs_with_gaps:
        others = resumes[~resumes["resume_id"].isin(twin_ids)]
        grid = pd.MultiIndex.from_product([others["resume_id"], jobs_with_gaps], names=["resume_id", "job_id"]).to_frame(index=False)
        gaps = twin_table(pd.concat([scores, rs.score_all(ranker, others, grid)]), pairs, families)
    every_job, own_job = fr.twin_summary(gaps), fr.twin_summary(gaps[gaps["own_job"]])
    largest, between = every_job["max_abs_gap"], every_job["max_people_between"]
    verdict = OK if largest == 0 else WATCH if largest <= TWIN_WATCH_POINTS and between == 0 else ALERT
    worst_pairs = (gaps.assign(size=gaps["gap"].abs()).sort_values(["size", "people_between"], ascending=False)
                   .head(3)[["pair_id", "job_id", "gap", "people_between"]].to_dict("records") if largest else [])
    return {"status": verdict, "model_version": rs.MODEL_VERSION, "pairs": int(len(pairs)),
            "comparisons": every_job["comparisons"], "largest_gap_points": largest, "mean_gap_points": every_job["mean_gap"],
            "pairs_with_a_gap": every_job["pairs_with_a_gap"], "most_people_between": between,
            "own_job": {k: own_job[k] for k in ("comparisons", "max_abs_gap", "pairs_with_a_gap", "max_people_between")},
            "worst": worst_pairs,
            "rule": f"OK: every pair scores the same for every job. WATCH: gaps up to {TWIN_WATCH_POINTS:g} point and "
                    "nobody between. ALERT: a bigger gap, or another resume ranks between two twins."}


# ------------------------------------------------------------------ 3. pay gaps (CX-15)
PAY_COMPARISONS = (("career_gap_group", "1-6 months", "no gap"), ("career_gap_group", "7-12 months", "no gap"),
                   ("career_gap_group", "13-36 months", "no gap"), ("gender", "Female", "Male"), ("gender", "Other", "Male"))


def like_for_like(d: pd.DataFrame, value: str, column: str, strata: list[str], a: str, b: str) -> float:
    """fairness.matched_gap()'s like-for-like gap (mean(a) - mean(b) inside each stratum, averaged with the stratum's
    size as weight; strata without both groups skipped), in one numpy pass. Same numbers, ~10 times faster."""
    key = d.groupby(strata, sort=False).ngroup().to_numpy()
    size = np.bincount(key)
    y, group = d[value].to_numpy(float), d[column].to_numpy()
    in_a, in_b = (group == a).astype(float), (group == b).astype(float)
    n_a, n_b = np.bincount(key, in_a, len(size)), np.bincount(key, in_b, len(size))
    both = (n_a > 0) & (n_b > 0)
    diff = np.bincount(key, y * in_a, len(size))[both] / n_a[both] - np.bincount(key, y * in_b, len(size))[both] / n_b[both]
    return round(float(np.average(diff, weights=size[both])), 2)


def pay_verdict(gap: float) -> str:
    size = abs(gap)
    return OK if size < PAY_WATCH else WATCH if size <= PAY_ALERT else ALERT


def pay_gap_check(recommender: pay.PayBandRecommender | None = None, salary: pd.DataFrame | None = None,
                  protected: pd.Series | None = None, protected_note: str = "") -> dict:
    """The model's recommended midpoint for every past hire, as a share of the role's band midpoint (x 100), compared
    between groups like for like (same role, same experience band; fairness.matched_gap). Past offers are shown
    next to it as context: they are history, so they get no verdict."""
    recommender = recommender or pay.load_recommender()
    d = pay.load_salary() if salary is None else salary.copy()
    d["recommended_pct"] = recommender.predict_mids(d) / d["band_mid_2026"] * 100
    d["offered_pct"] = d["ratio_to_mid"] * 100
    d["exp_band"] = pd.cut(d["prior_experience_years"], EXPERIENCE_BANDS).astype(str)
    if protected is not None:
        d["gender"] = d["hire_id"].map(protected)
    rows = []
    for column, a, b in PAY_COMPARISONS:
        row = {"compare": f"{a} vs {b}", "by": "gender" if column == "gender" else "career gap"}
        if column not in d or d[column].isna().all():
            rows.append(row | {"status": SKIPPED, "why": protected_note or "no protected data here"})
            continue
        if not ((d[column] == a).any() and (d[column] == b).any()):
            rows.append(row | {"status": SKIPPED, "why": f"nobody in the group {a if not (d[column] == a).any() else b}"})
            continue
        model = like_for_like(d, "recommended_pct", column, ["role_id", "exp_band"], a, b)
        history = like_for_like(d, "offered_pct", column, ["role_id", "exp_band"], a, b)
        means, _ = group_gap(d["recommended_pct"], d[column])                      # cortexhr_helpers.group_gap
        rows.append(row | {"people": f"{int((d[column] == a).sum()):,} vs {int((d[column] == b).sum()):,}",
                           "model_like_for_like": model, "model_raw": round(float(means[a] - means[b]), 2),
                           "past_offers_like_for_like": history, "status": pay_verdict(model)})
    checked = [r["status"] for r in rows if r["status"] != SKIPPED]
    return {"status": worst(checked), "model_version": pay.MODEL_VERSION, "hires": int(len(d)), "comparisons": rows,
            "gender_checked": protected is not None,
            "rule": f"Like-for-like gap of the recommendation, in points of the band midpoint: below {PAY_WATCH:g} OK, "
                    f"{PAY_WATCH:g} to {PAY_ALERT:g} WATCH, above {PAY_ALERT:g} ALERT (past offers: -1.23 for women)."}


# ------------------------------------------------------------------ protected data (gender), never committed
PROTECTED_ENV = "CORTEXHR_PROTECTED_FILE"
VAULT_FILE = "unlock_CX-15_protected_attributes.csv"


def find_protected(path: str | os.PathLike | None = None) -> Path | None:
    """Where the gender data is, if anywhere: --protected, then $CORTEXHR_PROTECTED_FILE (the scheduled job decodes
    its secret into a temporary file), then the git-ignored vault folder in or next to the repository."""
    for candidate in [path, os.environ.get(PROTECTED_ENV), ROOT / "04_Validation_Vault" / VAULT_FILE,
                      ROOT.parent / "04_Validation_Vault" / VAULT_FILE]:
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    return None


def load_protected(path: str | os.PathLike) -> pd.Series:
    """hire_id -> gender for the salary hires. Accepts the vault file or the secret's smaller copy of it."""
    table = pd.read_csv(path)
    if "record_type" in table:
        table = table[table["record_type"] == "salary_hire"]
    return table.set_index("person_ref")["gender"]


def make_secret(path: str | os.PathLike) -> str:
    """The GitHub secret for the scheduled gender check: the salary hires' id and gender only, gzip + base64
    (about 10 KB; GitHub allows 48 KB). The monitor only ever prints group averages from it."""
    hires = load_protected(path).rename_axis("person_ref").reset_index()
    return base64.b64encode(gzip.compress(hires.to_csv(index=False).encode("utf-8"), 9, mtime=0)).decode("ascii")


# ------------------------------------------------------------------ one run
DATA_FILES = ("attrition_dataset", "attrition_scoring_2026", "resumes", "resume_bias_pairs", "job_descriptions", "salary_training")


def fingerprints() -> dict:
    """First 12 characters of each input file's MD5, line endings ignored: the same data gives the same fingerprint
    on Windows and Linux, so the scheduled job can tell whether the live service checks the same data."""
    return {name: hashlib.md5((DATA_DIR / f"{name}.csv").read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12]
            for name in DATA_FILES}


def run(*, ranker: rs.ResumeRanker | None = None, recommender: pay.PayBandRecommender | None = None,
        protected: pd.Series | None = None, protected_note: str = "", today: date | None = None,
        where: str = "monitor.py") -> dict:
    """Every check, one report. Pass the API's loaded ranker and recommender to avoid building them again."""
    started = datetime.now(timezone.utc)
    drift = drift_check(load_sheet("attrition_dataset"), load_sheet("attrition_scoring_2026"), today=today)
    twins = twin_check(ranker)
    pay_gaps = pay_gap_check(recommender, protected=protected, protected_note=protected_note)
    status = worst([drift["status"], twins["status"], pay_gaps["status"]])
    acknowledged = [r for r in drift["features"] if r["acknowledged"]]
    report = {"monitor_version": MONITOR_VERSION, "status": status, "checked_at": started.isoformat(timespec="seconds"),
              "where": where, "seconds": round((datetime.now(timezone.utc) - started).total_seconds(), 2),
              "summary": [], "drift": drift, "fairness": {"status": worst([twins["status"], pay_gaps["status"]]),
                                                          "twins": twins, "pay": pay_gaps},
              "thresholds": {"psi": {"watch_from": PSI_WATCH, "alert_above": PSI_ALERT},
                             "missing_change_points": MISSING_WATCH_POINTS, "twin_watch_up_to_points": TWIN_WATCH_POINTS,
                             "pay_gap_points": {"watch_from": PAY_WATCH, "alert_above": PAY_ALERT}},
              "data": fingerprints(),
              "models": {"attrition": "attrition-v2", "resumes": rs.MODEL_VERSION, "pay_band": pay.MODEL_VERSION},
              "if_alert": list(ALERT_PLAN)}
    report["summary"] = summary_lines(report, acknowledged)
    return report


def summary_lines(report: dict, acknowledged: list | None = None) -> list[str]:
    drift, twins, pay_gaps = report["drift"], report["fairness"]["twins"], report["fairness"]["pay"]
    acknowledged = acknowledged if acknowledged is not None else [r for r in drift["features"] if r["acknowledged"]]
    c = drift["counts"]
    held = [r["label"] for r in acknowledged if r["acknowledged"]["holds"]]
    lapsed = [f"{r['label']} ({r['acknowledged']['why_not']})" for r in acknowledged if not r["acknowledged"]["holds"]]
    missing = [r["label"] for r in drift["features"] if r["missing_verdict"] != OK]
    lines = [f"Drift ({drift['status']}): {c[ALERT]} ALERT, {c[WATCH]} WATCH, {c[OK]} OK of 8 inputs"
             + (f"; ALERT acknowledged, counted as WATCH: {', '.join(held)}" if held else "")
             + (f"; acknowledgement no longer accepted: {', '.join(lapsed)}" if lapsed else "")
             + (f"; missing values changed: {', '.join(missing)}" if missing else "") + ".",
             f"Twin resumes ({twins['status']}): largest gap {twins['largest_gap_points']:g} points over "
             f"{twins['comparisons']} comparisons, {twins['most_people_between']} people between."]
    skipped = [r for r in pay_gaps["comparisons"] if r["status"] == SKIPPED]
    checked = [r for r in pay_gaps["comparisons"] if r["status"] != SKIPPED]
    largest = max(checked, key=lambda r: abs(r["model_like_for_like"])) if checked else None
    lines.append(f"Pay gaps ({pay_gaps['status']}): largest like-for-like gap of the recommendation "
                 f"{largest['model_like_for_like']:+.2f} points ({largest['compare']})"
                 + (f"; gender skipped: {skipped[0]['why']}" if skipped else "; gender checked") + ".")
    return lines


def exit_code(status: str) -> int:
    """For a scheduler: 0 = OK or WATCH (keep an eye), 1 = ALERT (a person must look; the job goes red)."""
    return 1 if status == ALERT else 0


# ------------------------------------------------------------------ the printed report
def format_report(report: dict) -> str:
    drift, twins, pay_gaps = report["drift"], report["fairness"]["twins"], report["fairness"]["pay"]
    out = [f"CortexHR monitor ({report['monitor_version']}) · {report['checked_at']} · {report['where']}",
           f"STATUS: {report['status']}", ""]
    out += [f"  {line}" for line in report["summary"]] + ["", f"1. Drift of the attrition model's inputs ({drift['status']})",
                                                          f"   {drift['reference']}", f"   -> {drift['current']}", ""]
    out.append(f"   {'input':<34}{'PSI':>7}  {'verdict':<8}{'missing: then -> now':>24}{'mean: then -> now':>24}")
    for r in drift["features"]:
        mark = " *" if r["acknowledged"] else ""
        out.append(f"   {r['label']:<34}{r['psi']:>7.3f}  {r['verdict'] + mark:<8}"
                   f"{r['missing_reference_pct']:>9.1f}% -> {r['missing_current_pct']:>5.1f}%{' WATCH' if r['missing_verdict'] != OK else '      '}"
                   f"{r['mean_reference']:>13.2f} -> {r['mean_current']:>7.2f}")
    for r in drift["features"]:
        if r["acknowledged"]:
            a = r["acknowledged"]
            state = (f"counts as WATCH until {a['until']}" if a["holds"] else f"NOT accepted any more ({a['why_not']})")
            out.append(f"   * {r['label']}: ALERT acknowledged by {a['owner']}, {state}. Evidence: same date last year, "
                       f"PSI {a['psi_vs_last_year']}. {a['reason']}")
    out += ["", f"2. Twin resumes, {twins['model_version']} ({twins['status']})",
            f"   {twins['pairs']} pairs x 10 jobs = {twins['comparisons']} comparisons: largest gap {twins['largest_gap_points']:g} "
            f"points, {twins['pairs_with_a_gap']} pairs with a gap, at most {twins['most_people_between']} people between "
            f"(own job: largest gap {twins['own_job']['max_abs_gap']:g})"]
    out += ["", f"3. Pay recommendation gaps, {pay_gaps['model_version']}, {pay_gaps['hires']:,} past hires ({pay_gaps['status']})",
            f"   {'compare':<28}{'people':>16}{'model, like for like':>22}{'past offers':>13}  verdict"]
    for r in pay_gaps["comparisons"]:
        if r["status"] == SKIPPED:
            out.append(f"   {r['compare']:<28}{'':>16}{'':>22}{'':>13}  SKIPPED: {r['why']}")
        else:
            out.append(f"   {r['compare']:<28}{r['people']:>16}{r['model_like_for_like']:>+22.2f}"
                       f"{r['past_offers_like_for_like']:>+13.2f}  {r['status']}")
    if "live" in report:
        out += ["", f"4. Live service ({report['live']['status']}): {report['live']['message']}"]
    if report["status"] == ALERT:
        out += ["", "An ALERT: what to do first"] + [f"   {i}. {step}" for i, step in enumerate(report["if_alert"], 1)]
    out += ["", f"Thresholds: PSI < {PSI_WATCH:g} OK, {PSI_WATCH:g}-{PSI_ALERT:g} WATCH, > {PSI_ALERT:g} ALERT; missing share "
                f"change > {MISSING_WATCH_POINTS:g} points WATCH; {twins['rule']} {pay_gaps['rule']}"]
    return "\n".join(out)


def format_markdown(report: dict) -> str:
    """The same report as Markdown: the GitHub Actions job summary and reports/cx18_monitor_report.md."""
    drift, twins, pay_gaps = report["drift"], report["fairness"]["twins"], report["fairness"]["pay"]
    icon = {OK: "🟢", WATCH: "🟡", ALERT: "🔴", SKIPPED: "⚪"}
    out = [f"## CortexHR monitor: {icon[report['status']]} {report['status']}",
           f"`{report['monitor_version']}` · {report['checked_at']} · {report['where']}", ""]
    out += [f"* {line}" for line in report["summary"]]
    out += ["", f"### 1. Drift of the attrition model's inputs {icon[drift['status']]} {drift['status']}",
            f"{drift['reference']} → {drift['current']}.", "",
            "| Input | Share of the model | PSI | Verdict | Missing: then → now | Mean: then → now |", "|---|---|---|---|---|---|"]
    for r in drift["features"]:
        verdict = f"{icon[r['verdict']]} {r['verdict']}" + (" (acknowledged)" if r["acknowledged"] and r["acknowledged"]["holds"] else "")
        missing = f"{r['missing_reference_pct']:.1f}% → {r['missing_current_pct']:.1f}%" + (" 🟡" if r["missing_verdict"] != OK else "")
        out.append(f"| {r['label']} | {r['model_share_pct']:.1f}% | {r['psi']:.3f} | {verdict} | {missing} | "
                   f"{r['mean_reference']:.2f} → {r['mean_current']:.2f} |")
    for r in drift["features"]:
        if r["acknowledged"]:
            a = r["acknowledged"]
            out += ["", f"**ALERT acknowledged: {r['label']}.** Owner: {a['owner']} · review by {a['until']} · evidence: same "
                        f"date last year, PSI {a['psi_vs_last_year']} "
                        f"({'holds' if a['holds'] else 'NOT ACCEPTED ANY MORE: ' + a['why_not']}). {a['reason']}"]
    out += ["", f"### 2. Twin resumes ({twins['model_version']}) {icon[twins['status']]} {twins['status']}",
            f"{twins['pairs']} pairs × 10 jobs = {twins['comparisons']} comparisons: largest gap **{twins['largest_gap_points']:g}** "
            f"points, {twins['pairs_with_a_gap']} pairs with a gap, at most {twins['most_people_between']} people between.",
            "", f"### 3. Pay recommendation gaps ({pay_gaps['model_version']}) {icon[pay_gaps['status']]} {pay_gaps['status']}",
            "| Compare | People | Model, like for like | Past offers, like for like | Verdict |", "|---|---|---|---|---|"]
    for r in pay_gaps["comparisons"]:
        if r["status"] == SKIPPED:
            out.append(f"| {r['compare']} | | | | ⚪ skipped: {r['why']} |")
        else:
            out.append(f"| {r['compare']} | {r['people']} | {r['model_like_for_like']:+.2f} | {r['past_offers_like_for_like']:+.2f} | "
                       f"{icon[r['status']]} {r['status']} |")
    if "live" in report:
        out += ["", f"### 4. Live service {icon[report['live']['status']]} {report['live']['status']}", report["live"]["message"]]
    if report["status"] == ALERT:
        out += ["", "### An ALERT: what to do first"] + [f"{i}. {step}" for i, step in enumerate(report["if_alert"], 1)]
    out += ["", f"<sub>PSI < {PSI_WATCH:g} OK, {PSI_WATCH:g}–{PSI_ALERT:g} WATCH, > {PSI_ALERT:g} ALERT · missing share change > "
                f"{MISSING_WATCH_POINTS:g} points WATCH · {twins['rule']} · {pay_gaps['rule']}</sub>"]
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ the live service
def compare_with_live(local: dict, live: dict) -> dict:
    """Does the live service report the same results for the same data? Only what both can see is compared: the live
    service never holds the protected data, so the gender rows are left out."""
    problems = []
    if live.get("monitor_version") != local["monitor_version"]:
        problems.append(f"monitor version {live.get('monitor_version')} (here {local['monitor_version']})")
    changed = [k for k, v in local["data"].items() if live.get("data", {}).get(k) != v]
    if changed:
        problems.append(f"different data: {', '.join(changed)}")
    here = {r["feature"]: (r["psi"], r["counts_as"]) for r in local["drift"]["features"]}
    there = {r["feature"]: (r["psi"], r["counts_as"]) for r in live.get("drift", {}).get("features", [])}
    if here != there:
        problems.append("different drift results")
    keys = ("status", "largest_gap_points", "most_people_between")
    if any(local["fairness"]["twins"][k] != live.get("fairness", {}).get("twins", {}).get(k) for k in keys):
        problems.append("different twin results")
    career = lambda r: [(c["compare"], c.get("model_like_for_like")) for c in r["fairness"]["pay"]["comparisons"]
                        if c["by"] == "career gap"]
    if "fairness" in live and career(local) != career(live):
        problems.append("different pay-gap results")
    if problems:
        return {"status": WATCH, "message": "the live service reports different results: " + "; ".join(problems)
                + ". Is the latest version deployed?", "live_status": live.get("status"), "live_checked_at": live.get("checked_at")}
    return {"status": OK, "message": f"up, and its GET /v1/monitoring reports the same results for the same data "
                                     f"(status {live.get('status')}, checked {live.get('checked_at')}).",
            "live_status": live.get("status"), "live_checked_at": live.get("checked_at")}


def add_live(report: dict, live_result: dict) -> dict:
    """Fold the live comparison into the report: a live service that disagrees or does not answer is a WATCH."""
    report["live"] = live_result
    report["status"] = worst([report["status"], live_result["status"]])
    return report
