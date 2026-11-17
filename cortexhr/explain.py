"""CX-14 · Explain every person's attrition risk: score, band and 3 reasons in plain English.

How a reason is made:
  1. SHAP (TreeExplainer) splits each person's score into one contribution per model input. attrition-v2 is a
     calibrated ensemble of 5 LightGBM models, so the contributions of the 5 are averaged (log-odds units).
  2. The 139 model inputs are summed into 22 DRIVERS a person can understand (all one-hot columns of department go
     to one driver; 'months since last raise' and 'raise overdue band' to another, ...).
  3. The 3 drivers that push the score UP the most become the reasons, each turned into a sentence that states the
     person's own value next to the typical value among the employees scored.

Wording rules (fixed after reading rows aloud, see notebook 14):
  * say what the company can look at, never blame the person ("Joined 8 months ago ...", not "short tenure");
  * a driver that is a pattern in past data, not something the person did, says so (tenure, role, education ...);
  * SENSITIVE drivers (attendance and leave can reflect health or family; experience stands in for age) are worded
    without numbers and with a care note;
  * a value close to the typical one is called that, never presented as unusual;
  * a weak driver starts with "Small effect:"; every row says it needs human review.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from cortexhr_helpers import risk_bands

from . import attrition as at
from .paths import load_sheet

MODEL_NOTE = ("Needs human review: a support signal for HR, never a decision on its own. The reasons are what raised "
              "this score in the model, not proof of why anyone would leave. Bands: High = top 10%, Medium = next 20% "
              "of the employees scored together.")
SMALL_EFFECT = 0.05        # log-odds: below this a reason starts with "Small effect:"
OUTPUT_COLUMNS = ["prediction_id", "employee_id", "department_id", "as_of_date", "risk_score_12m", "risk_band",
                  "top_reason_1", "top_reason_2", "top_reason_3", "model_version", "model_note"]


@dataclass(frozen=True)
class Driver:
    label: str                  # short name for charts and tables
    kind: str                   # "act" = the company can look at it; "context" = a pattern; "sensitive" = handle with care
    features: tuple             # model inputs (exact names, or prefixes ending in "_" for one-hot groups)


DRIVERS = {
    "engagement": Driver("Engagement survey score", "act", ("last_engagement_score", "missingindicator_last_engagement_score")),
    "manager_changes": Driver("Manager changes", "act", ("manager_changes_12m",)),
    "time_in_position": Driver("New to the company or position", "context",
                               ("tenure_months", "missingindicator_tenure_months", "months_since_last_promotion",
                                "missingindicator_months_since_last_promotion", "never_promoted", "promotions_received")),
    "raise": Driver("Pay raises", "act", ("months_since_last_raise", "raise_overdue_band_", "last_raise_pct",
                                          "raises_received", "underpaid_and_overdue")),
    "pay": Driver("Pay against the role midpoint", "act", ("comp_ratio", "log_annual_fixed_pay")),
    "performance": Driver("Last performance review", "act", ("last_performance_rating", "missingindicator_last_performance_rating")),
    "bonus": Driver("Bonus in the last 6 months", "act", ("hist_bonus_share_6m", "hist_bonus_months_6m")),
    "workload": Driver("Working hours and overtime", "act", ("avg_hours_worked_3m", "avg_overtime_hours_per_month_3m")),
    "work_from_home": Driver("Work-from-home days", "act", ("wfh_share_3m", "work_mode_")),
    "training": Driver("Training", "act", ("training_hours_12m",)),
    "commute": Driver("Commute", "context", ("commute_distance_km", "missingindicator_commute_distance_km")),
    "attendance_leave": Driver("Attendance and leave", "sensitive",
                               ("attendance_rate_3m", "late_arrivals_3m", "unpaid_leave_days_6m", "paid_leave_days_6m",
                                "hist_unpaid_absence_days_3m", "hist_longest_unpaid_streak_3m", "hist_lop_days_3m",
                                "hist_attendance_trend")),
    "experience": Driver("Overall experience", "sensitive", ("total_experience_years",)),
    "department": Driver("Department turnover", "context", ("dept_attrition_rate_prior_12m", "department_id_")),
    "role": Driver("Role", "context", ("role_id_",)),
    "job_level": Driver("Job level", "context", ("job_level",)),
    "previous_employers": Driver("Previous employers", "context", ("previous_employers_count",)),
    "transfers": Driver("Internal transfers", "context", ("internal_transfers",)),
    "location": Driver("Work location", "context", ("work_location_",)),
    "contract": Driver("Contract type", "context", ("employment_type_",)),
    "education": Driver("Education", "context", ("highest_education_",)),
}


def driver_of(feature: str) -> str:
    """Which driver a model input belongs to (exact name first, then one-hot prefix)."""
    for key, d in DRIVERS.items():
        if feature in d.features:
            return key
    for key, d in DRIVERS.items():
        if any(p.endswith("_") and feature.startswith(p) for p in d.features):
            return key
    raise KeyError(f"model input {feature!r} has no driver: add it to DRIVERS")


# ------------------------------------------------------------------ SHAP
def shap_values(bundle: dict, rows: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """SHAP contributions (log-odds) per person and model input, averaged over the 5 LightGBM models inside the
    calibrated v2, and the average base value. For each of the 5, base + contributions = its raw score exactly."""
    import warnings

    import shap

    features = bundle["pipeline"].named_steps["features"]
    X = features.transform(rows)
    values, bases = [], []
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="LightGBM binary classifier with TreeExplainer")   # a notice, not a problem
        for part in bundle["pipeline"].named_steps["model"].calibrated_classifiers_:
            explainer = shap.TreeExplainer(part.estimator)
            values.append(np.asarray(explainer.shap_values(X)))
            bases.append(float(np.ravel(explainer.expected_value)[-1]))
    return pd.DataFrame(np.mean(values, axis=0), columns=X.columns, index=rows.index), float(np.mean(bases))


def driver_contributions(shap_df: pd.DataFrame) -> pd.DataFrame:
    """Sum the contributions of each driver's inputs (SHAP values add up, so a sum is still exact)."""
    groups = {c: driver_of(c) for c in shap_df.columns}
    return shap_df.T.groupby(pd.Series(groups)).sum().T[[k for k in DRIVERS if k in set(groups.values())]]


def raw_values(bundle: dict, rows: pd.DataFrame) -> pd.DataFrame:
    """The person's own values, cleaned and with the engineered features, before scaling (what a sentence quotes)."""
    return bundle["pipeline"].named_steps["features"][:-1].transform(rows)


def typical_values(raw: pd.DataFrame) -> pd.Series:
    """The typical (median) value among the employees being scored: 'typical' in a sentence means this."""
    return raw.select_dtypes("number").median()


# ------------------------------------------------------------------ sentences
# Which side of a value raises the risk in v2 (from the SHAP values: e.g. LOW engagement, HIGH manager changes).
RISKY_SIDE = {"last_engagement_score": "low", "manager_changes_12m": "high", "tenure_months": "low",
              "months_since_last_raise": "high", "last_raise_pct": "low", "raises_received": "low", "comp_ratio": "low",
              "log_annual_fixed_pay": "low", "last_performance_rating": "low", "hist_bonus_share_6m": "low",
              "avg_hours_worked_3m": "high", "avg_overtime_hours_per_month_3m": "high", "wfh_share_3m": "low",
              "training_hours_12m": "low", "commute_distance_km": "high", "dept_attrition_rate_prior_12m": "high",
              "previous_employers_count": "high", "internal_transfers": "high"}


def _n(x, unit: str) -> str:
    x = int(round(float(x)))
    return f"{x} {unit}" if x == 1 else f"{x} {unit}s"


def _typical(feature: str, value: float, typical: float, shown: str) -> str:
    """'(typical 3.6)' when the person is clearly on the risky side; otherwise say it is close to typical,
    so a reader never sees a typical value presented as if it were unusual."""
    side = RISKY_SIDE.get(feature)
    margin = max(abs(typical) * 0.05, 1e-9)
    risky = (value < typical - margin) if side == "low" else (value > typical + margin) if side == "high" else True
    return f"(typical {shown})" if risky else f"(close to the typical {shown})"


def sentence(key: str, r: pd.Series, t: pd.Series, parts: pd.Series) -> str:
    """One driver as a sentence HR can read out. r = the person's values, t = typical values,
    parts = this person's SHAP contribution of each model input (to see which input of the driver matters)."""
    def top(*names):                                       # the input of this driver that pushes the score up most
        cols = [c for c in parts.index if any(c == n or (n.endswith("_") and c.startswith(n)) for n in names)]
        return max(cols, key=lambda c: parts[c]) if cols else None

    def typ(feature, fmt="{:.0f}"):
        return _typical(feature, float(r[feature]), float(t[feature]), fmt.format(t[feature]))

    if key == "engagement":
        if pd.isna(r["last_engagement_score"]):
            return "No engagement survey answer on record (answering is voluntary)"
        return f"Engagement survey score was {r['last_engagement_score']:.1f} out of 5 {typ('last_engagement_score', '{:.1f}')}"
    if key == "manager_changes":
        return f"{_n(r['manager_changes_12m'], 'manager change')} in the last 12 months {typ('manager_changes_12m')}"
    if key == "time_in_position":
        tenure, since = float(r["tenure_months"]), r["months_since_last_promotion"]
        promoted = r["never_promoted"] != 1 and not pd.isna(since)
        if promoted and since < 24:
            return (f"Moved into the current position {_n(since, 'month')} ago: a new position is a common time to "
                    f"leave in past data, so check the support around the move")
        if promoted:
            return f"No promotion for {since / 12:.0f} years: check growth and career plans"
        if tenure < 24:
            return (f"Joined {_n(tenure, 'month')} ago: the first two years are when people leave most often in past "
                    f"data, so check onboarding and manager support")
        if top("tenure_months", "never_promoted", "months_since_last_promotion", "promotions_received") == "never_promoted":
            return f"Not promoted since joining {tenure / 12:.0f} years ago: check growth and career plans"
        return (f"With the company for {tenure / 12:.1f} years: people with less time here left more often in past "
                f"data, so check support and growth")
    if key == "raise":
        main = top("months_since_last_raise", "raise_overdue_band_", "last_raise_pct", "raises_received", "underpaid_and_overdue")
        if main == "last_raise_pct":
            return f"Last pay raise was {r['last_raise_pct']:.1f}% {typ('last_raise_pct', '{:.1f}%')}"
        if main == "raises_received":
            return f"{_n(r['raises_received'], 'pay raise')} so far {typ('raises_received')}"
        if main == "underpaid_and_overdue":
            return "Paid below the role midpoint and no pay raise for over a year"
        return f"No pay raise for {_n(r['months_since_last_raise'], 'month')} {typ('months_since_last_raise')}"
    if key == "pay":
        if top("comp_ratio", "log_annual_fixed_pay") == "log_annual_fixed_pay":
            lakh, typical_lakh = float(r["annual_fixed_pay"]) / 1e5, float(t["annual_fixed_pay"]) / 1e5
            return f"Annual fixed pay is {lakh:.1f} lakh {_typical('log_annual_fixed_pay', lakh, typical_lakh, f'{typical_lakh:.1f} lakh')}"
        def gap(x):
            return "at" if abs(1 - x) < 0.005 else f"{abs(1 - x):.0%} {'below' if x < 1 else 'above'}"
        c, tc = float(r["comp_ratio"]), float(t["comp_ratio"])
        return f"Paid {gap(c)} the midpoint of the pay band for the role {_typical('comp_ratio', c, tc, gap(tc))}"
    if key == "performance":
        if pd.isna(r["last_performance_rating"]):
            return "No performance rating on record yet: check that goals and reviews are in place"
        return (f"Last performance rating was {r['last_performance_rating']:.0f} of 5 {typ('last_performance_rating')}: "
                f"check that goals and support are clear")
    if key == "bonus":
        return f"Bonus in the last 6 months was {r['hist_bonus_share_6m']:.0%} of fixed pay {typ('hist_bonus_share_6m', '{:.0%}')}"
    if key == "workload":
        if top("avg_hours_worked_3m", "avg_overtime_hours_per_month_3m") == "avg_overtime_hours_per_month_3m":
            return (f"Overtime averaged {r['avg_overtime_hours_per_month_3m']:.0f} hours a month in the last 3 months "
                    f"{typ('avg_overtime_hours_per_month_3m')}")
        return f"Worked {r['avg_hours_worked_3m']:.1f} hours a day on average in the last 3 months {typ('avg_hours_worked_3m', '{:.1f}')}"
    if key == "work_from_home":
        share = f"{r['wfh_share_3m']:.0%} of days in the last 3 months {typ('wfh_share_3m', '{:.0%}')}"
        if r["work_mode"] == "Onsite":
            return f"Works onsite, so few work-from-home days: {share}"
        return f"Worked from home on {share}"
    if key == "training":
        return f"Training in the last 12 months: {r['training_hours_12m']:.0f} hours {typ('training_hours_12m')}"
    if key == "commute":
        return f"Commute of {r['commute_distance_km']:.0f} km {typ('commute_distance_km', '{:.0f} km')}"
    if key == "attendance_leave":
        return "Attendance or leave changed recently: details stay private; ask with care, there can be health or family reasons"
    if key == "experience":
        return "Career stage (years of experience): a pattern in past data, never a reason to treat anyone differently"
    if key == "department":
        return (f"Their department lost {r['dept_attrition_rate_prior_12m']:.0%} of its people last year "
                f"{typ('dept_attrition_rate_prior_12m', '{:.0%}')}")
    if key == "role":
        return f"More people left role {r['role_id']} in past data: a pattern about the role, not this person"
    if key == "job_level":
        return f"More people at job level {r['job_level']:.0f} left in past data: a pattern, not about this person"
    if key == "previous_employers":
        return f"Has worked for {_n(r['previous_employers_count'], 'other employer')} before {typ('previous_employers_count')}"
    if key == "transfers":
        return f"{_n(r['internal_transfers'], 'internal transfer')} so far {typ('internal_transfers')}"
    if key == "location":
        return f"More people left the {r['work_location']} office in past data: a pattern about the location"
    if key == "contract":
        return f"On a {str(r['employment_type']).lower()}: more people on this contract type left in past data"
    if key == "education":
        return "Education background: a pattern in past data, not about this person"
    raise KeyError(key)


NOTHING_ELSE = "No other factor raises this score noticeably"


def reason_pairs(contrib: pd.Series, r: pd.Series, t: pd.Series, parts: pd.Series, k: int = 3) -> list[tuple]:
    """(driver, sentence) for the k drivers that raise this person's score the most. A weak driver starts with
    "Small effect:"; a weak driver whose value is close to typical is noise to a reader, so it is skipped."""
    out = []
    for key, value in contrib[contrib > 0].sort_values(ascending=False).items():
        text = sentence(key, r, t, parts)
        if value < SMALL_EFFECT and "close to the typical" in text:
            continue
        out.append((key, ("Small effect: " if value < SMALL_EFFECT else "") + text))
        if len(out) == k:
            break
    return out + [(None, NOTHING_ELSE)] * (k - len(out))


def top_reasons(contrib: pd.Series, r: pd.Series, t: pd.Series, parts: pd.Series, k: int = 3) -> list[str]:
    return [text for _, text in reason_pairs(contrib, r, t, parts, k)]


# ------------------------------------------------------------------ the report
def risk_report(bundle: dict, rows: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Score, band and 3 reasons for every row, in the columns of sample_attrition_risk.
    Returns (report, contributions): contributions = SHAP per person and driver, for charts and checks."""
    report, contrib, _ = risk_report_with_drivers(bundle, rows)
    return report, contrib


def risk_report_with_drivers(bundle: dict, rows: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """risk_report() plus which driver each of the 3 reasons comes from (CX-17: the chat counts the most common
    drivers among high-risk people without parsing sentences). The report itself is identical."""
    score = at.predict_proba(bundle, rows)
    shap_df, _ = shap_values(bundle, rows)
    contrib = driver_contributions(shap_df)
    raw = raw_values(bundle, rows)
    typical = typical_values(raw)
    pairs = [reason_pairs(contrib.iloc[i], raw.iloc[i], typical, shap_df.iloc[i]) for i in range(len(rows))]
    reasons = [[text for _, text in p] for p in pairs]
    drivers = pd.DataFrame([[key for key, _ in p] for p in pairs], columns=["driver_1", "driver_2", "driver_3"],
                           index=rows["employee_id"].to_numpy())
    report = pd.DataFrame({
        "prediction_id": [f"AR-{i:04d}" for i in range(1, len(rows) + 1)],
        "employee_id": rows["employee_id"].to_numpy(), "department_id": rows["department_id"].to_numpy(),
        "as_of_date": rows["observation_date"].astype(str).to_numpy(), "risk_score_12m": np.round(score, 3),
        "risk_band": risk_bands(np.round(score, 3)),       # banded on the score as shown: equal scores, equal band
        "top_reason_1": [r[0] for r in reasons], "top_reason_2": [r[1] for r in reasons], "top_reason_3": [r[2] for r in reasons],
        "model_version": bundle["model_version"], "model_note": MODEL_NOTE,
    })
    return report[OUTPUT_COLUMNS], contrib.set_index(rows["employee_id"].to_numpy()), drivers


def batch_report(version: str = at.MODEL_VERSION) -> dict:
    """The batch the API serves: every active employee in attrition_scoring_2026, scored ONCE when the API starts
    (bands are relative to the batch, so one person cannot be banded alone)."""
    from datetime import datetime

    bundle = at.load_attrition(version)
    rows = load_sheet("attrition_scoring_2026")
    report, _, drivers = risk_report_with_drivers(bundle, rows)
    return {"report": report.set_index("employee_id", drop=False), "drivers": drivers, "model_version": bundle["model_version"],
            "as_of": str(report["as_of_date"].iloc[0]), "rows": len(report),
            "rebuilt_on_load": bool(bundle.get("rebuilt_on_load")), "loaded_at": datetime.now().isoformat(timespec="seconds")}


def check_format(report: pd.DataFrame, sample: pd.DataFrame) -> dict:
    """Does the report match the sample file's shape: same columns in the same order, same people, and the bands
    rule (risk_bands on the scores shown: High = top 10%, Medium = next 20%; ties at a cut share a band)?"""
    return {"same_columns_in_order": list(report.columns) == list(sample.columns),
            "same_rows": len(report) == len(sample),
            "same_employees_in_order": bool((report["employee_id"].to_numpy() == sample["employee_id"].to_numpy()).all()),
            "same_ids": bool((report["prediction_id"].to_numpy() == sample["prediction_id"].to_numpy()).all()),
            "same_bands_rule": bool((risk_bands(report["risk_score_12m"]) == report["risk_band"].to_numpy()).all()),
            "three_reasons_each": bool(report[["top_reason_1", "top_reason_2", "top_reason_3"]].notna().all().all()),
            "human_review_on_every_row": bool(report["model_note"].str.contains("human review").all())}


COLOUR_BY = {   # the raw value that colours each driver in the SHAP summary chart (categorical drivers: grey)
    "engagement": "last_engagement_score", "manager_changes": "manager_changes_12m", "time_in_position": "tenure_months",
    "raise": "months_since_last_raise", "pay": "comp_ratio", "performance": "last_performance_rating",
    "bonus": "hist_bonus_share_6m", "workload": "avg_hours_worked_3m", "work_from_home": "wfh_share_3m",
    "training": "training_hours_12m", "commute": "commute_distance_km", "attendance_leave": "attendance_rate_3m",
    "experience": "total_experience_years", "department": "dept_attrition_rate_prior_12m", "job_level": "job_level",
    "previous_employers": "previous_employers_count", "transfers": "internal_transfers",
}


def summary_explanation(contrib: pd.DataFrame, raw: pd.DataFrame):
    """A shap.Explanation at driver level (readable names), for shap.plots.beeswarm / bar."""
    import shap

    data = np.column_stack([raw[COLOUR_BY[k]].astype(float).to_numpy() if k in COLOUR_BY else np.full(len(raw), np.nan)
                            for k in contrib.columns])
    return shap.Explanation(values=contrib.to_numpy(), data=data, feature_names=[DRIVERS[k].label for k in contrib.columns])

