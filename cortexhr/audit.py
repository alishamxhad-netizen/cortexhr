"""CX-01 data-audit checks for attrition_dataset.

Every function here returns a small pandas table so the notebook can show it and the
tests can assert on it. Nothing in this module changes the data: fixes live in cleaning.py.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier

# ---------------------------------------------------------------- column roles
TARGET = "left_within_12m"

# Identifiers and bookkeeping: useful for joins and splits, never model inputs.
ID_COLUMNS = ["row_id", "employee_id", "observation_date", "source"]

# Written only when (and after) a person leaves -> blank for everyone who stayed.
POST_OUTCOME_COLUMNS = [
    "exit_date",
    "resignation_date",
    "exit_reason",
    "exit_interview_done",
    "fnf_settlement_amount",
]

# A second label: 1 only for people who left by resignation, so it contains the answer.
LABEL_COLUMNS = ["voluntary_left_within_12m"]

LEAKAGE_COLUMNS = POST_OUTCOME_COLUMNS + LABEL_COLUMNS


def model_input_columns(df: pd.DataFrame) -> list[str]:
    """Columns that are allowed to be model inputs: everything except IDs, the target and leakage."""
    banned = set(ID_COLUMNS) | set(LEAKAGE_COLUMNS) | {TARGET}
    return [c for c in df.columns if c not in banned]


# ---------------------------------------------------------------- basic checks
def find_duplicates(df: pd.DataFrame, ignore: tuple[str, ...] = ("row_id",)) -> pd.DataFrame:
    """Later copies of rows that are identical on every column except `ignore`.

    `df.duplicated()` alone reports 0 here, because the copies got new row_id values.
    """
    cols = [c for c in df.columns if c not in ignore]
    return df[df.duplicated(subset=cols, keep="first")]


def missing_summary(df: pd.DataFrame, target: str = TARGET) -> pd.DataFrame:
    """Missing count and share per column, plus the leave rate when the value is missing vs present."""
    rows = []
    for col in df.columns:
        is_missing = df[col].isna()
        n = int(is_missing.sum())
        if n == 0:
            continue
        rows.append(
            {
                "column": col,
                "n_missing": n,
                "pct_missing": round(100 * n / len(df), 1),
                "left_rate_if_missing": round(df.loc[is_missing, target].mean(), 3),
                "left_rate_if_present": round(df.loc[~is_missing, target].mean(), 3) if n < len(df) else np.nan,
            }
        )
    return pd.DataFrame(rows).sort_values("n_missing", ascending=False).reset_index(drop=True)


def implied_midpoint_ratio(df: pd.DataFrame) -> pd.Series:
    """annual_fixed_pay / comp_ratio gives the role midpoint each row implies.

    Divided by the median implied midpoint of the same role it should be close to 1.
    A value near 10 means the pay has an extra digit while comp_ratio is normal: a typo.
    """
    implied_mid = df["annual_fixed_pay"] / df["comp_ratio"]
    role_median = implied_mid.groupby(df["role_id"]).transform("median")
    return implied_mid / role_median


def salary_typo_rows(df: pd.DataFrame, threshold: float = 5.0) -> pd.DataFrame:
    """Rows whose pay disagrees with their own comp_ratio by more than `threshold` times."""
    ratio = implied_midpoint_ratio(df)
    out = df.loc[ratio > threshold, ["row_id", "employee_id", "role_id", "job_level", "annual_fixed_pay", "comp_ratio"]]
    return out.assign(implied_midpoint_vs_role=ratio[ratio > threshold].round(1))


# Each rule: (problem name, column, plain-English rule, function that returns a True mask for BAD rows)
RANGE_RULES = [
    ("Negative tenure", "tenure_months", "tenure_months must be >= 0",
     lambda d: d["tenure_months"] < 0),
    ("Negative total experience", "total_experience_years", "total_experience_years must be >= 0",
     lambda d: d["total_experience_years"] < 0),
    ("Experience shorter than tenure", "total_experience_years",
     "total experience includes tenure, so it must be >= tenure_months / 12",
     lambda d: d["total_experience_years"] < d["tenure_months"] / 12 - 0.05),
    ("Attendance rate above 100%", "attendance_rate_3m", "attendance_rate_3m must be between 0 and 1",
     lambda d: (d["attendance_rate_3m"] > 1) | (d["attendance_rate_3m"] < 0)),
    ("WFH share outside 0-100%", "wfh_share_3m", "wfh_share_3m must be between 0 and 1",
     lambda d: (d["wfh_share_3m"] < 0) | (d["wfh_share_3m"] > 1)),
    ("Raise older than the job", "months_since_last_raise",
     "months_since_last_raise cannot exceed tenure_months",
     lambda d: d["months_since_last_raise"] > d["tenure_months"]),
    ("Promotion older than the job", "months_since_last_promotion",
     "months_since_last_promotion cannot exceed tenure_months",
     lambda d: d["months_since_last_promotion"] > d["tenure_months"]),
    ("Hours worked out of range", "avg_hours_worked_3m", "avg_hours_worked_3m between 0 and 24",
     lambda d: (d["avg_hours_worked_3m"] < 0) | (d["avg_hours_worked_3m"] > 24)),
    ("Engagement score out of 1-5", "last_engagement_score", "last_engagement_score between 1 and 5",
     lambda d: (d["last_engagement_score"] < 1) | (d["last_engagement_score"] > 5)),
    ("Rating out of 1-5", "last_performance_rating", "last_performance_rating between 1 and 5",
     lambda d: (d["last_performance_rating"] < 1) | (d["last_performance_rating"] > 5)),
    ("Negative counts", "late_arrivals_3m/leave days/training",
     "counts and hours can never be negative",
     lambda d: (d[["late_arrivals_3m", "unpaid_leave_days_6m", "paid_leave_days_6m",
                   "training_hours_12m", "avg_overtime_hours_per_month_3m",
                   "commute_distance_km"]] < 0).any(axis=1)),
]


def range_checks(df: pd.DataFrame) -> pd.DataFrame:
    """Run every rule in RANGE_RULES. Rows with n_rows > 0 are real problems."""
    rows = []
    for name, col, rule, bad in RANGE_RULES:
        mask = bad(df).fillna(False).astype(bool)
        rows.append(
            {
                "check": name,
                "column": col,
                "rule": rule,
                "n_rows": int(mask.sum()),
                "by_source": df.loc[mask, "source"].value_counts().to_dict() if "source" in df else {},
                "examples": ", ".join(df.loc[mask, "employee_id"].astype(str).head(4)),
            }
        )
    return pd.DataFrame(rows)


def category_variants(series: pd.Series) -> pd.DataFrame:
    """Group spellings that differ only by case, spaces or hyphens (e.g. 'BENGALURU' vs 'Bengaluru').

    Synonyms such as Bangalore/Bengaluru or Madras/Chennai need human knowledge: check value_counts too.
    """
    counts = series.value_counts(dropna=True)
    key = counts.index.to_series().astype(str).str.lower().str.replace(r"[\s\-_]+", " ", regex=True).str.strip()
    out = pd.DataFrame({"value": counts.index, "count": counts.to_numpy(), "normalised": key.to_numpy()})
    out["spellings_in_group"] = out.groupby("normalised")["value"].transform("count")
    return out.sort_values(["normalised", "count"], ascending=[True, False]).reset_index(drop=True)


# ---------------------------------------------------------------- leakage proof
def _cv(seed: int = 42) -> StratifiedKFold:
    return StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)


def single_column_cv_auc(x: pd.Series, y: pd.Series, seed: int = 42) -> float:
    """Honest (5-fold, out-of-fold) ROC-AUC of a model that sees ONE column only.

    Numbers -> small decision tree (missing values get their own indicator).
    Text    -> one-hot + logistic regression (blank becomes its own category).
    0.5 = no signal, 0.70 = the whole honest model, ~1.0 = the column contains the answer.
    """
    if pd.api.types.is_numeric_dtype(x):
        X = x.to_frame()
        model = make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            DecisionTreeClassifier(max_depth=3, min_samples_leaf=20, random_state=0),
        )
    else:
        X = x.astype("object").where(x.notna(), "MISSING").astype(str).to_frame()
        model = make_pipeline(OneHotEncoder(handle_unknown="ignore"), LogisticRegression(max_iter=1000))
    return float(cross_val_score(model, X, y, cv=_cv(seed), scoring="roc_auc").mean())


def single_feature_auc_table(df: pd.DataFrame, target: str = TARGET, columns: list[str] | None = None) -> pd.DataFrame:
    """single_column_cv_auc for many columns, labelled by role (leakage / id / candidate feature)."""
    columns = columns or [c for c in df.columns if c != target]
    rows = []
    for col in columns:
        role = "LEAKAGE suspect" if col in LEAKAGE_COLUMNS else "id / metadata" if col in ID_COLUMNS else "candidate feature"
        rows.append({"column": col, "role": role, "cv_roc_auc": round(single_column_cv_auc(df[col], df[target]), 3)})
    return pd.DataFrame(rows).sort_values("cv_roc_auc", ascending=False).reset_index(drop=True)


def leakage_evidence(df: pd.DataFrame, columns: list[str] | None = None, target: str = TARGET) -> pd.DataFrame:
    """For each suspect: how often it is filled for leavers vs stayers, and how well it predicts alone."""
    columns = columns or LEAKAGE_COLUMNS
    y = df[target]
    rows = []
    for col in columns:
        filled = df[col].notna() & (df[col] != 0) if col in LABEL_COLUMNS else df[col].notna()
        rows.append(
            {
                "column": col,
                "filled_for_leavers_%": round(100 * filled[y == 1].mean(), 1),
                "filled_for_stayers_%": round(100 * filled[y == 0].mean(), 1),
                "left_rate_when_filled": round(y[filled].mean(), 3) if filled.any() else np.nan,
                "cv_auc_is_filled_flag": round(single_column_cv_auc(filled.astype(int), y), 3),
                "cv_auc_raw_column": round(single_column_cv_auc(df[col], y), 3),
            }
        )
    return pd.DataFrame(rows)


def to_markdown_table(df: pd.DataFrame) -> str:
    """Render a DataFrame as a GitHub Markdown table (no extra 'tabulate' dependency)."""
    def cell(v) -> str:
        return str(v).replace("|", "\\|").replace("\n", " ")

    header = "| " + " | ".join(cell(c) for c in df.columns) + " |"
    rule = "|" + "|".join("---" for _ in df.columns) + "|"
    body = ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([header, rule, *body])


def label_timing_check(df: pd.DataFrame, target: str = TARGET) -> dict:
    """Confirm the label rule (exit within 12 months after observation_date) and find people
    who had already resigned on or before the observation date (outcome already known)."""
    obs = pd.to_datetime(df["observation_date"])
    exit_ = pd.to_datetime(df["exit_date"])
    resign = pd.to_datetime(df["resignation_date"])
    days_to_exit = (exit_ - obs).dt.days
    rule_label = days_to_exit.between(1, 366).astype(int)
    already = resign.notna() & (resign <= obs)
    return {
        "label_mismatches": int((rule_label != df[target]).sum()),
        "days_to_exit_min": int(days_to_exit.min()),
        "days_to_exit_max": int(days_to_exit.max()),
        "already_resigned_at_observation": int(already.sum()),
        "already_resigned_by_source": df.loc[already, "source"].value_counts().to_dict(),
        "already_resigned_mask": already,
    }
