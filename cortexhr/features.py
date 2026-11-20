"""CX-02 · Reusable feature pipeline.

build_pipeline() turns RAW rows (the shape of attrition_dataset or attrition_scoring_2026) into
model-ready numbers. The same object is fitted once on training rows and then reused, unchanged,
on test rows and on new people.

    raw rows
      │ 1 guard      drop the target and leakage columns, check required columns exist
      │ 2 clean      CX-01 row fixes; learns role pay midpoints in fit()        (training rows only)
      │ 3 history    attendance & payroll summaries from months ON OR BEFORE observation_date
      │ 4 engineer   HR features: raise_overdue_band, underpaid_and_overdue, log pay
      │ 5 preprocess impute + scale numbers, impute + one-hot text            (learned in fit())
      ▼
    model-ready numbers (pandas DataFrame, no blanks)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .audit import ID_COLUMNS, LEAKAGE_COLUMNS, TARGET, find_duplicates
from .cleaning import fix_values, learn_role_midpoints
from .paths import load_sheet

# ------------------------------------------------------------------ column decisions (from the CX-01 audit)
FORBIDDEN_COLUMNS = [TARGET, *LEAKAGE_COLUMNS]          # never reach any step after the guard
KEY_COLUMNS = ["employee_id", "observation_date"]       # used to join history, never as features

NUMERIC_FEATURES = [
    "job_level", "tenure_months", "total_experience_years", "previous_employers_count",
    "commute_distance_km", "log_annual_fixed_pay", "comp_ratio", "raises_received", "last_raise_pct",
    "months_since_last_raise", "promotions_received", "months_since_last_promotion", "internal_transfers",
    "last_performance_rating", "last_engagement_score", "manager_changes_12m", "training_hours_12m",
    "attendance_rate_3m", "late_arrivals_3m", "avg_overtime_hours_per_month_3m", "avg_hours_worked_3m",
    "wfh_share_3m", "unpaid_leave_days_6m", "paid_leave_days_6m", "dept_attrition_rate_prior_12m",
]
FLAG_FEATURES = ["never_promoted", "underpaid_and_overdue"]          # already 0/1
CATEGORICAL_FEATURES = [
    "department_id", "role_id", "work_location", "work_mode", "employment_type",
    "highest_education", "raise_overdue_band",
]
HISTORY_FEATURES = [
    "hist_unpaid_absence_days_3m", "hist_longest_unpaid_streak_3m", "hist_lop_days_3m",
    "hist_attendance_trend", "hist_bonus_months_6m", "hist_bonus_share_6m",
]

# Raw columns the pipeline needs (engineered ones are built from these).
RAW_FEATURE_COLUMNS = [
    "department_id", "role_id", "job_level", "work_location", "work_mode", "employment_type",
    "highest_education", "tenure_months", "total_experience_years", "previous_employers_count",
    "commute_distance_km", "annual_fixed_pay", "comp_ratio", "raises_received", "last_raise_pct",
    "months_since_last_raise", "promotions_received", "months_since_last_promotion", "internal_transfers",
    "last_performance_rating", "last_engagement_score", "manager_changes_12m", "training_hours_12m",
    "attendance_rate_3m", "late_arrivals_3m", "avg_overtime_hours_per_month_3m", "avg_hours_worked_3m",
    "wfh_share_3m", "unpaid_leave_days_6m", "paid_leave_days_6m", "dept_attrition_rate_prior_12m",
]

RAISE_BANDS = ["on cycle (0-12m)", "overdue (13-18m)", "long overdue (18m+)"]


def feature_lists(use_history: bool = True, exclude: tuple[str, ...] = ()) -> dict[str, list[str]]:
    """The model-input columns by type. Used by build_pipeline() and checked by the tests.
    exclude: inputs a model version leaves out on purpose (attrition-v3 leaves out an age stand-in, CX-20)."""
    lists = {"numeric": NUMERIC_FEATURES, "flags": FLAG_FEATURES, "categorical": CATEGORICAL_FEATURES}
    if use_history:
        lists["history"] = HISTORY_FEATURES
    lists = {kind: [c for c in cols if c not in exclude] for kind, cols in lists.items()}
    banned = set(FORBIDDEN_COLUMNS) | set(ID_COLUMNS)
    clash = banned & {c for cols in lists.values() for c in cols}
    if clash:  # a safety net: this can only happen if someone edits the lists above
        raise ValueError(f"Forbidden columns in the feature lists: {sorted(clash)}")
    return lists


def required_raw_columns(use_history: bool = True) -> list[str]:
    return RAW_FEATURE_COLUMNS + (KEY_COLUMNS if use_history else [])


# ------------------------------------------------------------------ step 1: guard
class ColumnGuard(BaseEstimator, TransformerMixin):
    """Drops the target and every leakage column, and fails loudly if a required column is missing."""

    def __init__(self, required: list[str] | None = None):
        self.required = required

    def _check(self, X):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("The pipeline expects a pandas DataFrame of raw rows (one row per employee).")
        missing = [c for c in (self.required or []) if c not in X.columns]
        if missing:
            raise ValueError(f"Input is missing required columns: {missing}")

    def fit(self, X, y=None):
        self._check(X)
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        self._check(X)
        return X.drop(columns=[c for c in FORBIDDEN_COLUMNS if c in X.columns])


# ------------------------------------------------------------------ step 2: clean
class RowCleaner(BaseEstimator, TransformerMixin):
    """Applies the CX-01 fixes row by row (cortexhr.cleaning.fix_values).

    fit() learns the median pay midpoint of each role from TRAINING rows; transform() uses it to
    catch salary typos in any later row (test rows, new hires) without looking at them first.
    """

    def __init__(self, salary_typo_threshold: float = 5.0):
        self.salary_typo_threshold = salary_typo_threshold

    def fit(self, X, y=None):
        self.role_midpoints_ = learn_role_midpoints(X)
        return self

    def transform(self, X):
        fixed, _ = fix_values(X, self.role_midpoints_, self.salary_typo_threshold)
        return fixed


# ------------------------------------------------------------------ step 3: point-in-time history
def prepare_attendance(attendance: pd.DataFrame) -> pd.DataFrame:
    out = attendance.copy()
    out["month"] = pd.to_datetime(out["month"])
    return out.drop_duplicates(["employee_id", "month"], keep="first")


def prepare_payroll(payroll: pd.DataFrame) -> pd.DataFrame:
    """Parse months and keep ONE pay row per employee-month (the sheet has 15 double payments)."""
    out = payroll.copy()
    out["month"] = pd.to_datetime(out["month"])
    return out.drop_duplicates(["employee_id", "month"], keep="first")


def _months_before(monthly: pd.DataFrame, keys: pd.DataFrame, months: int, skip: int = 0) -> pd.DataFrame:
    """Monthly rows for each (employee_id, observation_date) key inside a look-back window.

    Window = the `months` months that end `skip` months before the observation date, e.g. for an
    observation date of 2025-09-30: months=3 -> Jul, Aug, Sep 2025; months=3, skip=3 -> Apr, May, Jun.
    Nothing AFTER the observation date can ever enter: that is what keeps the join leakage-free.
    """
    m = keys.merge(monthly, on="employee_id", how="inner")
    end = m["observation_date"] - pd.DateOffset(months=skip)
    start = end - pd.DateOffset(months=months)
    return m[(m["month"] <= end) & (m["month"] > start)]


def history_summary(keys: pd.DataFrame, attendance: pd.DataFrame, payroll: pd.DataFrame) -> pd.DataFrame:
    """One row per (employee_id, observation_date) with the HISTORY_FEATURES columns."""
    group = ["employee_id", "observation_date"]
    att3 = _months_before(attendance, keys, 3).groupby(group).agg(
        hist_unpaid_absence_days_3m=("unpaid_absence_days", "sum"),
        hist_longest_unpaid_streak_3m=("longest_unpaid_streak_days", "max"),
        rate_last3=("attendance_rate", "mean"),
    )
    att_prev3 = _months_before(attendance, keys, 3, skip=3).groupby(group).agg(rate_prev3=("attendance_rate", "mean"))
    pay3 = _months_before(payroll, keys, 3).groupby(group).agg(hist_lop_days_3m=("lop_days", "sum"))
    pay6 = _months_before(payroll, keys, 6).groupby(group).agg(
        hist_bonus_months_6m=("variable_pay", lambda s: int((s > 0).sum())),
        variable_6m=("variable_pay", "sum"),
        fixed_6m=("monthly_fixed_gross", "sum"),
    )
    out = att3.join([att_prev3, pay3, pay6], how="outer")
    out["hist_attendance_trend"] = out["rate_last3"] - out["rate_prev3"]   # negative = attendance falling
    out["hist_bonus_share_6m"] = (out["variable_6m"] / out["fixed_6m"]).clip(0, 1)
    return out[HISTORY_FEATURES]


class HistoryFeatures(BaseEstimator, TransformerMixin):
    """Adds attendance and payroll summaries using ONLY months on or before each row's observation_date.

    attendance / payroll: the monthly sheets. None = read attendance_monthly_features and
    payroll_monthly_features from 03_Data when fit() is called.
    Rows with no monthly history (the 2,000 historical_extension rows) get blanks here; the
    preprocess step fills them with the training median.
    """

    def __init__(self, attendance: pd.DataFrame | None = None, payroll: pd.DataFrame | None = None):
        self.attendance = attendance
        self.payroll = payroll

    def fit(self, X, y=None):
        att = self.attendance if self.attendance is not None else load_sheet("attendance_monthly_features")
        pay = self.payroll if self.payroll is not None else load_sheet("payroll_monthly_features")
        self.attendance_ = prepare_attendance(att)
        self.payroll_ = prepare_payroll(pay)
        return self

    def transform(self, X):
        out = X.copy()
        obs = pd.to_datetime(out["observation_date"])
        keys = pd.DataFrame({"employee_id": out["employee_id"], "observation_date": obs}).drop_duplicates()
        summary = history_summary(keys, self.attendance_, self.payroll_)
        idx = pd.MultiIndex.from_arrays([out["employee_id"], obs])
        joined = summary.reindex(idx)                       # same order as X; blanks where no history
        for col in HISTORY_FEATURES:
            out[col] = joined[col].to_numpy(dtype=float)
        return out


# ------------------------------------------------------------------ step 4: engineered HR features
def raise_overdue_band(months_since_last_raise: pd.Series) -> pd.Series:
    """HR's appraisal cycle is 12 months: on cycle (0-12), overdue (13-18), long overdue (18+)."""
    bands = pd.cut(months_since_last_raise, bins=[-np.inf, 12, 18, np.inf], labels=RAISE_BANDS)
    return bands.astype("object")


class FeatureEngineer(BaseEstimator, TransformerMixin):
    """Stateless HR features (nothing learned, so nothing can leak).

    raise_overdue_band     the headline feature: how far past the annual raise cycle a person is
    underpaid_and_overdue  paid below the role midpoint (comp_ratio < 1) AND no raise for 12+ months
    log_annual_fixed_pay   pay on a log scale (a 1-lakh gap matters more at 3 lakh than at 30 lakh)
    """

    def fit(self, X, y=None):
        self.n_features_in_ = X.shape[1]   # nothing to learn; this marks the step as fitted
        return self

    def transform(self, X):
        out = X.copy()
        out["raise_overdue_band"] = raise_overdue_band(out["months_since_last_raise"])
        out["underpaid_and_overdue"] = ((out["comp_ratio"] < 1) & (out["months_since_last_raise"] > 12)).astype(int)
        out["log_annual_fixed_pay"] = np.log1p(out["annual_fixed_pay"].astype(float))
        return out


# ------------------------------------------------------------------ step 5 + the whole pipeline
def build_preprocessor(use_history: bool = True, exclude: tuple[str, ...] = ()) -> ColumnTransformer:
    """Numbers: median-fill (+ 'was missing' columns) then scale. Text: fill 'Unknown' then one-hot.
    Every column NOT listed (ids, dates, source, anything unexpected, anything in `exclude`) is dropped."""
    cols = feature_lists(use_history, exclude)
    numeric = make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler())
    categorical = make_pipeline(
        SimpleImputer(strategy="constant", fill_value="Unknown"),
        OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=10, sparse_output=False),
    )
    transformers = [
        ("num", numeric, cols["numeric"]),
        ("flag", "passthrough", cols["flags"]),
        ("cat", categorical, cols["categorical"]),
    ]
    if use_history:
        # No 'was missing' column here: it would just say "historical_extension row" (a provenance flag).
        history = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
        transformers.append(("hist", history, cols["history"]))
    pre = ColumnTransformer(transformers, remainder="drop", verbose_feature_names_out=False)
    return pre.set_output(transform="pandas")


def build_pipeline(use_history: bool = True, attendance: pd.DataFrame | None = None,
                   payroll: pd.DataFrame | None = None, exclude: tuple[str, ...] = ()) -> Pipeline:
    """Raw rows in, model-ready numbers out. Fit it on TRAINING rows only, then reuse it everywhere.

    use_history: add point-in-time attendance & payroll summaries (step 3). Compare both in CX-03.
    Add a model at the end with:  Pipeline([("features", build_pipeline()), ("model", LogisticRegression())])
    """
    steps = [
        ("guard", ColumnGuard(required=required_raw_columns(use_history))),
        ("clean", RowCleaner()),
    ]
    if use_history:
        steps.append(("history", HistoryFeatures(attendance=attendance, payroll=payroll)))
    steps += [
        ("engineer", FeatureEngineer()),
        ("preprocess", build_preprocessor(use_history, exclude)),
    ]
    return Pipeline(steps)


def output_feature_names(pipe: Pipeline) -> list[str]:
    """Names of the model-ready columns a FITTED pipeline produces (same order as transform())."""
    return list(pipe.named_steps["preprocess"].get_feature_names_out())


# ------------------------------------------------------------------ training data helper
def load_training_data(drop_already_resigned: bool = False) -> tuple[pd.DataFrame, pd.Series]:
    """attrition_dataset without its 6 duplicate rows, split into raw X (no target) and y.

    Duplicates are removed HERE, before any split, because a pipeline step cannot delete rows.
    """
    df = load_sheet("attrition_dataset")
    df = df.drop(index=find_duplicates(df).index)
    if drop_already_resigned:
        resign = pd.to_datetime(df["resignation_date"])
        df = df[~(resign.notna() & (resign <= pd.to_datetime(df["observation_date"])))]
    df = df.reset_index(drop=True)
    return df.drop(columns=[TARGET]), df[TARGET]
