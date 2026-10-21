"""Tests for cortexhr.cleaning. Run from the repo root:  pytest -q"""
import pandas as pd
import pytest

from cortexhr import audit
from cortexhr.cleaning import clean_attrition, normalise_location, validate_clean
from cortexhr.paths import load_sheet


@pytest.fixture(scope="module")
def raw():
    return load_sheet("attrition_dataset")


@pytest.fixture(scope="module")
def cleaned(raw):
    return clean_attrition(raw)


@pytest.mark.parametrize("value, expected", [
    ("BENGALURU", "Bengaluru"), ("Bangalore", "Bengaluru"), (" bengaluru ", "Bengaluru"),
    ("Madras", "Chennai"), ("chennai", "Chennai"), ("Delhi-NCR", "Delhi NCR"), ("delhi ncr", "Delhi NCR"),
    ("Pune", "Pune"), ("Nagpur", "Nagpur"),
])
def test_normalise_location(value, expected):
    assert normalise_location(value) == expected


def test_all_validation_checks_pass(cleaned):
    clean, _ = cleaned
    report = validate_clean(clean)
    assert report["violations"].sum() == 0, report[report["violations"] > 0]


def test_rows_and_target_preserved(raw, cleaned):
    clean, _ = cleaned
    assert len(clean) == len(raw) - 6
    assert clean[audit.TARGET].sum() == raw[audit.TARGET].sum()  # duplicates were all stayers


def test_input_not_modified(raw):
    before = raw.copy()
    clean_attrition(raw)
    pd.testing.assert_frame_equal(raw, before)


def test_salary_typo_fixed(cleaned):
    clean, _ = cleaned
    pay = clean.set_index("employee_id")["annual_fixed_pay"]
    assert pay["EMP-0433"] == pytest.approx(1867176)


def test_structural_missing_filled_with_meaning(cleaned):
    clean, _ = cleaned
    never = clean["never_promoted"] == 1
    assert (clean.loc[never, "months_since_last_promotion"].dropna() == clean.loc[never, "tenure_months"].dropna()).all()
    assert (clean.loc[clean["raises_received"] == 0, "last_raise_pct"] == 0).all()


def test_no_statistical_imputation_here(cleaned):
    clean, _ = cleaned
    # Medians belong in the CX-02 pipeline (fitted on training folds), so these stay missing.
    assert clean["commute_distance_km"].isna().sum() == 55
    assert clean["last_engagement_score"].isna().sum() > 0


def test_drop_already_resigned_option(raw):
    clean, log = clean_attrition(raw, drop_already_resigned=True)
    assert len(clean) == len(raw) - 6 - 42
    assert "rows dropped" in set(log["action"])


def test_change_log_has_every_step(cleaned):
    _, log = cleaned
    assert {"Duplicate rows", "Salary typo outlier", "Negative tenure", "Target leakage"} <= set(log["step"])
