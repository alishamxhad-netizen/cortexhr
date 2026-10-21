"""Tests for the CX-02 feature pipeline. Run from the repo root:  pytest -q

The headline test is test_three_raw_rows: raw rows in, model-ready numbers out.
"""
import numpy as np
import pandas as pd
import pytest
from sklearn.base import clone

from cortexhr.audit import ID_COLUMNS, LEAKAGE_COLUMNS, TARGET
from cortexhr.features import (
    FORBIDDEN_COLUMNS, HISTORY_FEATURES, build_pipeline, feature_lists, load_training_data,
    output_feature_names, prepare_payroll, raise_overdue_band,
)
from cortexhr.paths import load_sheet

# Three deliberately awkward raw rows:
#   EMP-0433  snapshot, stayed, salary typo (pay has an extra digit)
#   EMP-0614  snapshot, LEFT, blank engagement score, city spelled "Bangalore"
#   HIST-0770 historical row, negative wfh_share_3m, blank commute, no monthly history at all
THREE = ["EMP-0433", "EMP-0614", "HIST-0770"]


@pytest.fixture(scope="module")
def raw():
    df = load_sheet("attrition_dataset")
    return df.drop_duplicates(subset=[c for c in df.columns if c != "row_id"])


@pytest.fixture(scope="module")
def fitted(raw):
    """Pipeline fitted on every row EXCEPT the three test rows, so they are truly 'new people'."""
    train = raw[~raw["employee_id"].isin(THREE)]
    return build_pipeline().fit(train.drop(columns=TARGET), train[TARGET])


@pytest.fixture(scope="module")
def three(raw):
    return raw[raw["employee_id"].isin(THREE)].set_index("employee_id").loc[THREE].reset_index()


def test_three_raw_rows(fitted, three):
    out = fitted.transform(three)                          # raw rows, target and leak columns included
    assert out.shape[0] == 3
    assert all(pd.api.types.is_numeric_dtype(t) for t in out.dtypes)
    assert not out.isna().any().any()
    assert np.isfinite(out.to_numpy()).all()
    banned = set(FORBIDDEN_COLUMNS) | set(ID_COLUMNS)
    assert not banned & set(out.columns)


def test_target_never_touched(fitted, three):
    with_target = fitted.transform(three)
    flipped = fitted.transform(three.assign(**{TARGET: 1 - three[TARGET]}))
    without = fitted.transform(three.drop(columns=TARGET))
    pd.testing.assert_frame_equal(with_target, flipped)
    pd.testing.assert_frame_equal(with_target, without)


def test_fit_ignores_y(raw):
    X, y = raw.drop(columns=TARGET), raw[TARGET]
    a = build_pipeline().fit(X, y).transform(X.head(20))
    b = build_pipeline().fit(X, y.sample(frac=1, random_state=0).to_numpy()).transform(X.head(20))
    pd.testing.assert_frame_equal(a, b)                    # shuffled labels -> identical features


def test_leakage_columns_ignored(fitted, three):
    normal = fitted.transform(three)
    garbage = three.copy()
    for col in LEAKAGE_COLUMNS:
        garbage[col] = "9999-12-31" if garbage[col].dtype == object or "date" in col else 123456
    pd.testing.assert_frame_equal(normal, fitted.transform(garbage))
    pd.testing.assert_frame_equal(normal, fitted.transform(three.drop(columns=LEAKAGE_COLUMNS)))


def test_feature_lists_are_clean():
    used = {c for cols in feature_lists(True).values() for c in cols}
    assert not used & set(FORBIDDEN_COLUMNS)
    assert not used & set(ID_COLUMNS)


def test_fit_on_training_rows_only(raw):
    X, y = raw.drop(columns=TARGET), raw[TARGET]
    train, test = X.iloc[:1500], X.iloc[1500:]
    pipe = build_pipeline(use_history=False).fit(train, y.iloc[:1500])
    num = pipe.named_steps["preprocess"].named_transformers_["num"]
    medians_before = num.named_steps["simpleimputer"].statistics_.copy()
    # learned numbers come from the training rows ...
    train_comp = pipe[:-1].transform(train)["comp_ratio"]
    assert num.named_steps["standardscaler"].mean_[list(num.feature_names_in_).index("comp_ratio")] == pytest.approx(train_comp.mean())
    # ... and transforming test rows never changes them
    pipe.transform(test)
    np.testing.assert_array_equal(medians_before, num.named_steps["simpleimputer"].statistics_)


def test_history_uses_no_future_months(raw):
    att = load_sheet("attendance_monthly_features")
    row = raw[raw["employee_id"] == "EMP-0002"].drop(columns=TARGET)      # observation date 2025-09-30
    base = build_pipeline(attendance=att).fit(row)[:-1].transform(row)
    future = att.copy()
    after = (future["employee_id"] == "EMP-0002") & (pd.to_datetime(future["month"]) > "2025-09-30")
    future.loc[after, ["unpaid_absence_days", "longest_unpaid_streak_days"]] = 25   # poison the future
    poisoned = build_pipeline(attendance=future).fit(row)[:-1].transform(row)
    pd.testing.assert_frame_equal(base[HISTORY_FEATURES], poisoned[HISTORY_FEATURES])


def test_rows_without_history_are_filled(fitted, three):
    staged = fitted[:-1].transform(three)
    assert staged.loc[2, HISTORY_FEATURES].isna().all()   # HIST-0770 has no monthly rows ...
    assert not fitted.transform(three).isna().any().any() # ... and is median-filled afterwards


def test_cleaning_runs_inside_pipeline(fitted, three):
    cleaned = fitted[:2].transform(three).set_index("employee_id")   # guard + clean only
    assert cleaned.loc["EMP-0433", "annual_fixed_pay"] == pytest.approx(1867176)   # typo fixed
    assert cleaned.loc["EMP-0614", "work_location"] == "Bengaluru"
    assert cleaned.loc["HIST-0770", "wfh_share_3m"] == 0.0


def test_scoring_rows_without_target_or_exit_columns(fitted):
    scoring = load_sheet("attrition_scoring_2026").head(3)
    out = fitted.transform(scoring)
    assert out.shape[0] == 3 and not out.isna().any().any()
    assert list(out.columns) == output_feature_names(fitted)


def test_unknown_category_does_not_crash(fitted, three):
    odd = three.assign(role_id="R999", work_location="Nagpur")
    assert not fitted.transform(odd).isna().any().any()


def test_bad_input_gives_clear_errors(fitted, three):
    with pytest.raises(ValueError, match="comp_ratio"):
        fitted.transform(three.drop(columns="comp_ratio"))
    with pytest.raises(TypeError):
        fitted.transform(three.to_numpy())


@pytest.mark.parametrize("months, band", [(0, "on cycle (0-12m)"), (12, "on cycle (0-12m)"),
                                          (13, "overdue (13-18m)"), (18, "overdue (13-18m)"),
                                          (19, "long overdue (18m+)")])
def test_raise_overdue_band(months, band):
    assert raise_overdue_band(pd.Series([months])).iloc[0] == band


def test_payroll_double_payments_removed():
    pay = load_sheet("payroll_monthly_features")
    assert len(pay) - len(prepare_payroll(pay)) == 15


def test_pipeline_can_be_cloned_for_cross_validation():
    clone(build_pipeline())   # cross_val_score clones the pipeline for every fold


def test_load_training_data():
    X, y = load_training_data()
    assert len(X) == 2383 and TARGET not in X.columns
    assert y.mean() == pytest.approx(0.1465, abs=0.001)
