"""clean_attrition(): every CX-01 audit decision in one repeatable function (CX-01 Level-up).

Design rules
------------
* Fix ERRORS here (duplicates, impossible values, typos, spellings) with rules that use no
  statistics of the data, so the same function can run on train, test and new rows.
* Do NOT impute with medians/means here. Statistical imputation belongs in the CX-02
  scikit-learn pipeline, fitted on training folds only (otherwise test data leaks into training).
* Drop leakage columns by default, and never invent a feature from them.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .audit import LEAKAGE_COLUMNS, TARGET, find_duplicates, implied_midpoint_ratio

CANONICAL_LOCATIONS = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
    "chennai": "Chennai", "madras": "Chennai",
    "delhi ncr": "Delhi NCR", "delhi": "Delhi NCR", "new delhi": "Delhi NCR",
    "hyderabad": "Hyderabad", "pune": "Pune",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "coimbatore": "Coimbatore", "kochi": "Kochi", "cochin": "Kochi", "erode": "Erode",
}
VALID_LOCATIONS = set(CANONICAL_LOCATIONS.values())


def normalise_location(value):
    """'  BENGALURU', 'Bangalore', 'bengaluru' -> 'Bengaluru'; 'Delhi-NCR' -> 'Delhi NCR'. Unknown cities pass through."""
    if pd.isna(value):
        return value
    key = " ".join(str(value).replace("-", " ").replace("_", " ").split()).lower()
    return CANONICAL_LOCATIONS.get(key, str(value).strip())


def learn_role_midpoints(df: pd.DataFrame) -> pd.Series:
    """Median implied role midpoint (annual_fixed_pay / comp_ratio) per role_id.

    This is a statistic of the data, so inside a pipeline it is learned in fit() on training rows only.
    """
    return (df["annual_fixed_pay"] / df["comp_ratio"]).groupby(df["role_id"]).median()


def salary_typo_mask(df: pd.DataFrame, role_midpoints: pd.Series, threshold: float = 5.0) -> pd.Series:
    """True where pay disagrees with its own comp_ratio by more than `threshold` times (an extra digit)."""
    implied = df["annual_fixed_pay"] / df["comp_ratio"]
    reference = df["role_id"].map(role_midpoints)
    return (implied / reference > threshold).fillna(False).astype(bool)


def fix_values(
    df: pd.DataFrame,
    role_midpoints: pd.Series | None = None,
    salary_typo_threshold: float = 5.0,
) -> tuple[pd.DataFrame, list[dict]]:
    """Row-by-row fixes from the CX-01 audit. Never drops rows or columns, never reads the target.

    role_midpoints: learned reference for the salary-typo check. None = learn it from `df` itself
    (fine for a one-off audit; a pipeline passes the midpoints it learned on training rows).
    Returns (fixed_df, log_entries).
    """
    out = df.copy()
    log: list[dict] = []

    def note(step, column, rows, action):
        log.append({"step": step, "column": column, "rows_changed": int(rows), "action": action})

    # Location spellings and synonyms -> one canonical name.
    before = out["work_location"].copy()
    out["work_location"] = out["work_location"].map(normalise_location)
    note("Inconsistent category", "work_location", (before != out["work_location"]).sum(), "mapped to canonical city")

    # Salary typo: pay has an extra digit while comp_ratio is normal -> divide by 10.
    if role_midpoints is None:
        role_midpoints = learn_role_midpoints(out)
    typo = salary_typo_mask(out, role_midpoints, salary_typo_threshold)
    out["annual_fixed_pay"] = out["annual_fixed_pay"].astype(float)
    out.loc[typo, "annual_fixed_pay"] = (out.loc[typo, "annual_fixed_pay"] / 10).round()
    note("Salary typo outlier", "annual_fixed_pay", typo.sum(), "divided by 10 (comp_ratio confirms scale)")

    # Negative tenure is impossible -> unknown (pipeline imputes it).
    neg_tenure = out["tenure_months"] < 0
    out["tenure_months"] = out["tenure_months"].astype(float)
    out.loc[neg_tenure, "tenure_months"] = np.nan
    note("Negative tenure", "tenure_months", neg_tenure.sum(), "set to missing")

    # Experience includes tenure, so it can never be below tenure in years (fixes negatives too).
    tenure_years = (out["tenure_months"] / 12).round(1)
    too_low = out["total_experience_years"] < tenure_years - 0.05
    out.loc[too_low, "total_experience_years"] = tenure_years[too_low]
    still_negative = out["total_experience_years"] < 0
    out.loc[still_negative, "total_experience_years"] = np.nan
    note("Experience below tenure / negative", "total_experience_years", too_low.sum() + still_negative.sum(),
         "raised to tenure in years (logical floor)")

    # Shares must be between 0 and 1.
    for col in ["attendance_rate_3m", "wfh_share_3m"]:
        bad = (out[col] < 0) | (out[col] > 1)
        out[col] = out[col].clip(0, 1)
        note("Share outside 0-1", col, bad.sum(), "clipped to [0, 1]")

    # Missing that has a meaning (no statistics needed).
    miss_edu = out["highest_education"].isna()
    out["highest_education"] = out["highest_education"].fillna("Unknown")
    note("Missing value", "highest_education", miss_edu.sum(), "filled with 'Unknown'")

    never_promoted = out["months_since_last_promotion"].isna() & (out["promotions_received"] == 0)
    out["never_promoted"] = never_promoted.astype(int)
    out.loc[never_promoted, "months_since_last_promotion"] = out.loc[never_promoted, "tenure_months"]
    note("Structural missing", "months_since_last_promotion", never_promoted.sum(),
         "never promoted -> months since joining, plus never_promoted flag")

    no_raise = out["last_raise_pct"].isna() & (out["raises_received"] == 0)
    out["last_raise_pct"] = out["last_raise_pct"].astype(float)
    out.loc[no_raise, "last_raise_pct"] = 0.0
    note("Structural missing", "last_raise_pct", no_raise.sum(), "no raise yet -> 0%")

    out["has_performance_rating"] = out["last_performance_rating"].notna().astype(int)
    note("Structural missing", "last_performance_rating", (out["has_performance_rating"] == 0).sum(),
         "kept missing (new joiners) + has_performance_rating flag; impute in pipeline")

    out["engagement_responded"] = out["last_engagement_score"].notna().astype(int)
    note("Survey non-response", "last_engagement_score", (out["engagement_responded"] == 0).sum(),
         "kept missing + engagement_responded flag; impute in pipeline")

    note("Missing value", "commute_distance_km", out["commute_distance_km"].isna().sum(),
         "kept missing; median-impute inside the pipeline")
    return out, log


def clean_attrition(
    df: pd.DataFrame,
    drop_leakage: bool = True,
    drop_already_resigned: bool = False,
    salary_typo_threshold: float = 5.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (clean_df, change_log). The input DataFrame is never modified.

    Table-level steps (drop duplicate rows, optionally drop already-resigned people, drop leakage
    columns) happen here; the row-level fixes are shared with the CX-02 pipeline via fix_values().

    drop_already_resigned: remove people whose resignation_date is on/before observation_date
        (their exit was already known at snapshot time). Default False; test both ways in CX-03.
    """
    out = df.copy()
    log: list[dict] = []

    def note(step, column, rows, action):
        log.append({"step": step, "column": column, "rows_changed": int(rows), "action": action})

    # 1. Exact duplicate rows (identical except row_id): keep the first copy.
    dups = find_duplicates(out)
    out = out.drop(index=dups.index)
    note("Duplicate rows", "all columns except row_id", len(dups), "dropped later copy, kept first")

    # 2. Already resigned at the observation date (uses resignation_date BEFORE it is dropped).
    if {"observation_date", "resignation_date"} <= set(out.columns):
        resign = pd.to_datetime(out["resignation_date"])
        already = resign.notna() & (resign <= pd.to_datetime(out["observation_date"]))
        if drop_already_resigned:
            out = out.loc[~already]
            note("Already resigned at snapshot", "resignation_date", already.sum(), "rows dropped")
        else:
            note("Already resigned at snapshot", "resignation_date", already.sum(), "kept (flagged in audit only)")

    # 3-8. Row-level fixes (shared with the pipeline).
    out, row_log = fix_values(out, salary_typo_threshold=salary_typo_threshold)
    log.extend(row_log)

    # 9. Types.
    out["observation_date"] = pd.to_datetime(out["observation_date"])

    # 10. Leakage columns out.
    if drop_leakage:
        present = [c for c in LEAKAGE_COLUMNS if c in out.columns]
        out = out.drop(columns=present)
        note("Target leakage", ", ".join(present), len(out), "columns dropped")

    return out.reset_index(drop=True), pd.DataFrame(log)


def validate_clean(df: pd.DataFrame) -> pd.DataFrame:
    """Checks that must all be 0 after clean_attrition(). Used by the notebook and the tests."""
    checks = {
        "duplicate rows (ignoring row_id)": len(find_duplicates(df)),
        "negative tenure": int((df["tenure_months"] < 0).sum()),
        "experience below tenure": int((df["total_experience_years"] < df["tenure_months"] / 12 - 0.1).sum()),
        "negative experience": int((df["total_experience_years"] < 0).sum()),
        "attendance_rate_3m outside 0-1": int(((df["attendance_rate_3m"] < 0) | (df["attendance_rate_3m"] > 1)).sum()),
        "wfh_share_3m outside 0-1": int(((df["wfh_share_3m"] < 0) | (df["wfh_share_3m"] > 1)).sum()),
        "unknown work_location spellings": int((~df["work_location"].isin(VALID_LOCATIONS)).sum()),
        "salary typo rows": int((implied_midpoint_ratio(df) > 5).sum()),
        "leakage columns present": sum(c in df.columns for c in LEAKAGE_COLUMNS),
        "missing highest_education": int(df["highest_education"].isna().sum()),
    }
    if TARGET in df:
        checks["missing target"] = int(df[TARGET].isna().sum())
    return pd.DataFrame({"check": list(checks), "violations": list(checks.values())})
