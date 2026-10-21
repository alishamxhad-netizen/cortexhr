"""Tests for cortexhr.audit. Run from the repo root:  pytest -q"""
import pandas as pd
import pytest

from cortexhr import audit
from cortexhr.paths import load_sheet


@pytest.fixture(scope="module")
def raw():
    return load_sheet("attrition_dataset")


def test_shape_and_target(raw):
    assert raw.shape == (2389, 42)
    assert set(raw[audit.TARGET].unique()) == {0, 1}
    assert raw[audit.TARGET].mean() == pytest.approx(0.146, abs=0.001)


def test_duplicates_hidden_by_row_id(raw):
    assert raw.duplicated().sum() == 0          # the naive check misses them
    assert len(audit.find_duplicates(raw)) == 6  # ignoring row_id finds them


def test_leakage_columns_are_blank_for_stayers(raw):
    stayers = raw[raw[audit.TARGET] == 0]
    for col in audit.POST_OUTCOME_COLUMNS:
        assert stayers[col].isna().all(), col
    assert (stayers["voluntary_left_within_12m"] == 0).all()


def test_model_inputs_never_contain_leakage_ids_or_target(raw):
    cols = set(audit.model_input_columns(raw))
    assert not cols & set(audit.LEAKAGE_COLUMNS)
    assert not cols & set(audit.ID_COLUMNS)
    assert audit.TARGET not in cols


def test_range_checks_find_planted_problems(raw):
    found = audit.range_checks(raw).set_index("check")["n_rows"]
    assert found["Negative tenure"] == 4
    assert found["Attendance rate above 100%"] == 2
    assert found["WFH share outside 0-100%"] > 0


def test_salary_typos(raw):
    assert set(audit.salary_typo_rows(raw)["employee_id"]) == {"EMP-0034", "EMP-0433", "EMP-0601"}


def test_single_column_auc_separates_leak_from_noise():
    y = pd.Series([0, 1] * 50)
    leak = y.map({0: None, 1: "2026-01-01"})        # filled only when the answer is 1
    noise = pd.Series(range(100)) % 7                # unrelated to y
    assert audit.single_column_cv_auc(leak, y) > 0.99
    assert audit.single_column_cv_auc(noise, y) < 0.75


def test_markdown_table_escapes_pipes():
    md = audit.to_markdown_table(pd.DataFrame({"a": ["x|y"], "b": [1]}))
    assert md.splitlines()[0] == "| a | b |"
    assert "x\\|y" in md
