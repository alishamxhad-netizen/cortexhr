"""CX-05 · Attendance anomaly detector (unsupervised: it never sees a label).

Two parts that check each other:
* an IsolationForest that learns what normal employee-months look like and scores how easy each
  row is to isolate (odd rows are isolated in fewer random splits);
* a few plain HR rules for things that are wrong by definition (no attendance at all, impossible
  hours, a week or more of unpaid absence in a row, late on about half the working days).

The hidden labels (unlock_CX-05) are used ONLY in measure_against_labels(), after flagging.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

MODEL_VERSION = "iforest-attendance-1.0"

# The 10 raw columns used by the kit's reference detector (anomaly_baselines).
BASELINE_FEATURES = [
    "scheduled_days", "present_days", "half_days_unpaid", "paid_leave_days", "unpaid_absence_days",
    "longest_unpaid_streak_days", "late_arrivals", "avg_hours_worked", "overtime_hours", "attendance_rate",
]

# My features: ratios (fair to part months) and change versus the person's own usual month.
# Paid leave counts as "explained" absence, so a month of approved leave (e.g. maternity) looks normal.
MODEL_FEATURES = [
    "presence_ratio", "covered_ratio", "unpaid_ratio", "longest_unpaid_streak_days", "half_days_unpaid",
    "late_per_present_day", "hours_per_present_day", "overtime_hours",
    "covered_drop_vs_own", "hours_shift_vs_own", "late_jump_vs_own",
]

# Rule thresholds: set from HR logic and visible gaps in the UNLABELLED data (see the notebook).
MAX_PLAUSIBLE_HOURS = 13.0        # average hours per day present; 13+ every day for a month is not credible
MIN_PLAUSIBLE_HOURS = 2.0         # average under 2 hours per day present
LONG_STREAK_DAYS = 5              # a full working week of unpaid absence in a row
FREQUENT_LATE = 10                # late on about half of a month's working days

REASONS = {
    "NO_ATTENDANCE": "No presence recorded for the whole month and it is not covered by paid leave",
    "IMPOSSIBLE_HOURS": "Average hours per day present is not physically plausible",
    "LONG_UNPAID_ABSENCE": "A working week or more of unpaid absence in a row",
    "FREQUENT_LATE": "Late on about half of the month's working days",
    "PATTERN_SHIFT": "Attendance pattern differs sharply from peers and from the person's own history",
}


# ------------------------------------------------------------------ features
ALL_EMPLOYEES = "__ALL__"   # reference row with company-wide medians, for people with no history yet


def _ratios(df: pd.DataFrame) -> pd.DataFrame:
    """The per-month ratios (no comparison with the person's history yet)."""
    out = df.copy()
    sched = out["scheduled_days"].clip(lower=1)
    present = out["present_days"]
    out["presence_ratio"] = present / sched
    out["covered_ratio"] = ((present + out["paid_leave_days"]) / sched).clip(upper=1)
    out["unpaid_ratio"] = out["unpaid_absence_days"] / sched
    out["late_per_present_day"] = out["late_arrivals"] / present.clip(lower=1)
    # avg_hours_worked is averaged over days present PLUS paid-leave days (a leave day counts as 0 hours),
    # so leave months look like "short days". Hours per day actually present removes that effect.
    recorded = present + out["paid_leave_days"]
    out["hours_per_present_day"] = np.where(present > 0, out["avg_hours_worked"] * recorded / present.clip(lower=1), np.nan)
    return out


def attendance_reference(df: pd.DataFrame) -> pd.DataFrame:
    """Each employee's usual month (median over all their months), plus a row ALL_EMPLOYEES with the
    company medians for people with no history. Saved next to the model so the API (CX-08) can compare
    one new month with the person's usual month. Uses no labels."""
    base = _ratios(df)
    by_emp = base.groupby("employee_id")
    ref = pd.DataFrame({
        "own_covered": by_emp["covered_ratio"].median(),
        # (an employee whose only months have zero presence has no hours at all -> NaN)
        "own_hours": by_emp["hours_per_present_day"].median(),
        "own_late": by_emp["late_per_present_day"].median(),
    })
    hours = base["hours_per_present_day"]
    ref.loc[ALL_EMPLOYEES] = [base["covered_ratio"].median(),
                              hours.median() if hours.notna().any() else np.nan,
                              base["late_per_present_day"].median()]
    return ref


def attendance_features(df: pd.DataFrame, reference: pd.DataFrame | None = None) -> pd.DataFrame:
    """Add the MODEL_FEATURES columns. Uses no labels.

    'own' = the employee's usual month from `reference`. Without a reference (batch audit) it is built
    from df itself, i.e. the median over all the person's months in df.
    """
    out = _ratios(df)
    ref = attendance_reference(df) if reference is None else reference
    company = ref.loc[ALL_EMPLOYEES]
    own = out[["employee_id"]].join(ref, on="employee_id")
    own_cov = own["own_covered"].fillna(company["own_covered"])
    own_hours = own["own_hours"]
    own_late = own["own_late"].fillna(company["own_late"])
    company_median = company["own_hours"]
    hours = out["hours_per_present_day"]
    out["hours_per_present_day"] = hours.fillna(own_hours).fillna(company_median)
    out["covered_drop_vs_own"] = own_cov - out["covered_ratio"]
    out["hours_shift_vs_own"] = (out["hours_per_present_day"] - own_hours.fillna(company_median)).abs()
    out["late_jump_vs_own"] = out["late_per_present_day"] - own_late
    return out


def attendance_rules(df: pd.DataFrame) -> pd.DataFrame:
    """One True/False column per rule (needs the columns from attendance_features)."""
    present = df["present_days"]
    rules = pd.DataFrame(index=df.index)
    rules["NO_ATTENDANCE"] = (present == 0) & (df["paid_leave_days"] < df["scheduled_days"] - 1)
    rules["IMPOSSIBLE_HOURS"] = (present > 0) & ((df["hours_per_present_day"] > MAX_PLAUSIBLE_HOURS)
                                                 | (df["hours_per_present_day"] < MIN_PLAUSIBLE_HOURS))
    rules["LONG_UNPAID_ABSENCE"] = (present > 0) & (df["longest_unpaid_streak_days"] >= LONG_STREAK_DAYS)
    rules["FREQUENT_LATE"] = df["late_arrivals"] >= FREQUENT_LATE
    return rules


# ------------------------------------------------------------------ detector
def isolation_forest(contamination: float = 0.03, seed: int = 42) -> IsolationForest:
    return IsolationForest(n_estimators=300, contamination=contamination, random_state=seed)


SCORE_TOLERANCE = 1e-9    # far below any real difference between two scores (about 1e-5)


def score_percentile(raw: np.ndarray, index, train_scores: np.ndarray | None = None) -> pd.Series:
    """Turn raw forest scores into 0-1 (share of rows that are less unusual).

    Batch: rank among the rows being scored. API: compare with the saved training scores, so one row
    gets the same number it would get inside the full batch."""
    if train_scores is None:
        return pd.Series(raw, index=index).rank(pct=True)
    # SCORE_TOLERANCE: another computer can compute the same score with different last digits (1e-16).
    # Many ordinary payslips share exactly the same score, so without the tolerance one row could drop
    # below its whole group and its percentile would move by up to 0.01.
    position = np.searchsorted(train_scores, raw + SCORE_TOLERANCE, side="right")
    return pd.Series(position / len(train_scores), index=index)


def detect(df: pd.DataFrame, contamination: float = 0.03, features: list[str] | None = None,
           seed: int = 42) -> pd.DataFrame:
    """Fit IsolationForest on the rows (no labels), apply the rules, and combine.

    Returns one row per employee-month with:
      model_flag, model_score (0-1, higher = more unusual), one column per rule, rule_flag,
      flagged (rule OR model), reason_code, reason_text, priority (for ranking the review list).
    """
    feats = attendance_features(df)
    cols = features or MODEL_FEATURES
    forest = isolation_forest(contamination, seed).fit(feats[cols])
    return apply_detector(df, forest, cols, feats=feats)


def apply_detector(df: pd.DataFrame, forest: IsolationForest, features: list[str] | None = None,
                   reference: pd.DataFrame | None = None, train_scores: np.ndarray | None = None,
                   feats: pd.DataFrame | None = None) -> pd.DataFrame:
    """Score rows with an already-fitted forest + the rules (CX-08: the API loads the forest once)."""
    feats = attendance_features(df, reference) if feats is None else feats
    cols = features or MODEL_FEATURES
    raw = -forest.score_samples(feats[cols])                       # higher = easier to isolate = odder
    out = df[["attendance_feature_id", "employee_id", "month"]].copy()
    out["model_score"] = score_percentile(raw, df.index, train_scores).round(4)
    out["model_flag"] = forest.predict(feats[cols]) == -1
    rules = attendance_rules(feats)
    out = out.join(rules)
    out["rule_flag"] = rules.any(axis=1)
    out["flagged"] = out["rule_flag"] | out["model_flag"]
    first_rule = rules.idxmax(axis=1).where(rules.any(axis=1))
    out["reason_code"] = first_rule.fillna("PATTERN_SHIFT").where(out["flagged"])
    out["reason_text"] = out["reason_code"].map(REASONS)
    # Review order: rule hits first (wrong by definition), then by how unusual the model finds the row.
    out["priority"] = out["rule_flag"].astype(int) + out["model_score"]
    return out


def review_queue(results: pd.DataFrame, per_month: int | None = 10) -> pd.DataFrame:
    """The ranked list HR actually reads: flagged rows, highest priority first, capped per month."""
    flagged = results[results["flagged"]].sort_values(["month", "priority"], ascending=[True, False])
    if per_month is not None:
        flagged = flagged.groupby("month", group_keys=False).head(per_month)
    return flagged.reset_index(drop=True)


def to_sample_format(results: pd.DataFrame, scored_at: str) -> pd.DataFrame:
    """Same columns as the kit's sample_anomaly_results sheet (money_at_risk is for payroll, CX-07)."""
    r = results[results["flagged"]].sort_values("priority", ascending=False).reset_index(drop=True)
    return pd.DataFrame({
        "result_id": [f"AN-{i:04d}" for i in range(1, len(r) + 1)],
        "source_dataset": "attendance_monthly_features",
        "record_id": r["attendance_feature_id"], "employee_id": r["employee_id"], "period": r["month"],
        "anomaly_score": r["model_score"].where(~r["rule_flag"], 1.0).round(3),
        "flagged": "Y", "reason_code": r["reason_code"], "reason_text": r["reason_text"],
        "money_at_risk": np.nan, "model_version": MODEL_VERSION, "scored_at": scored_at,
    })


# ------------------------------------------------------------------ measurement (labels used HERE only)
def measure_against_labels(flagged_ids, labels: pd.DataFrame, catch_rate) -> tuple[dict, pd.DataFrame]:
    """Overall catch_rate() plus recall per anomaly type. `catch_rate` is the kit helper."""
    overall = catch_rate(flagged_ids, labels["attendance_feature_id"])
    flagged = set(flagged_ids)
    per_type = (labels.assign(caught=labels["attendance_feature_id"].isin(flagged))
                .groupby("anomaly_type")["caught"].agg(injected="size", caught="sum"))
    per_type["recall"] = per_type["caught"] / per_type["injected"]
    return overall, per_type.sort_values("recall")
