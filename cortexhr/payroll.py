"""CX-06 · Payroll outlier detector (unsupervised: it never sees a label).

Two parts, like the attendance detector (CX-05):
* HR / payroll rules for payslips that are wrong by definition: a second payslip for the same person
  and month, negative or zero net pay, and "re-calculation" checks a payroll clerk does by hand
  (does gross equal fixed pay for the days paid + overtime + variable pay? is PF missing? ...);
* an IsolationForest on ratio features, as a safety net for odd payslips nobody wrote a rule for.

The hidden labels (unlock_CX-06) are used ONLY in measure_against_labels(), after flagging.

Pay rules this module relies on (all visible in the unlabelled data, see notebook 06, part 1):
* earned fixed pay = monthly_fixed_gross x payable_days / days in the month
* gross_pay        = earned fixed pay + overtime_pay + variable_pay
* overtime_pay     = 2 x hourly rate x overtime_hours_paid, hourly rate = monthly_fixed_gross / (26 days x 8 h)
* total_deductions = pf_employee + esi_employee + professional_tax + tds + other_deductions
* net_pay          = gross_pay - total_deductions
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from cortexhr.anomaly import score_percentile

MODEL_VERSION = "iforest-payroll-1.0"
KEY = "payroll_item_id"

# The kit's reference detector (anomaly_baselines): IsolationForest on these 6 columns at 2.5%.
BASELINE_FEATURES = ["gross_vs_fixed", "ded_ratio", "net_ratio", "overtime_hours_paid", "dup_flag", "net_pay"]
BASELINE_CONTAMINATION = 0.025

# My ratio features. Each one is about 1 (or 0) on a normal payslip; see RATIO_MEANING.
# Like CX-05, they are fair to part months: a joiner paid for 10 days is not "odd".
MODEL_FEATURES = [
    "gross_vs_earned", "gross_miss", "ded_ratio", "net_ratio", "net_miss",
    "fixed_vs_own", "pf_drop", "overtime_hours_paid", "ot_pay_miss",
]
RATIO_MEANING = {
    "gross_vs_fixed": "(benchmark) gross pay / monthly fixed gross. Low in part months, high in bonus months",
    "gross_vs_earned": "gross pay / fixed pay for the days paid. About 1; higher in bonus or overtime months, 0 if nothing paid",
    "gross_miss": "how far gross is from the re-calculated gross (fixed for the days paid + overtime + variable), as a share; 0 when it adds up",
    "ded_ratio": "total deductions / gross pay. Usually 0-0.3; above 1 means deductions are bigger than pay",
    "net_ratio": "net pay / gross pay (take-home share). Usually 0.7-1; below 0 means negative pay",
    "net_miss": "how far net is from gross minus deductions (and deductions from the sum of their parts), as a share of gross; 0 when it adds up",
    "fixed_vs_own": "monthly fixed gross / this employee's usual (median) fixed gross. About 1; raises move it by 5-30%",
    "pf_drop": "how much lower PF is than expected for the days paid (0 = as expected, 1 = missing); 0 for people who never pay PF",
    "overtime_hours_paid": "overtime hours paid this month (company cap: 50)",
    "ot_pay_miss": "how far overtime pay is from 2 x hourly rate x hours, as a share; 0 when it adds up or there is no overtime",
}

# Rule thresholds: payroll policy (data dictionary) or clear gaps in the UNLABELLED data (see the notebook).
OVERTIME_CAP_HOURS = 50           # data dictionary: "Overtime hours paid (capped at 50)"
HOURS_PER_MONTH = 26 * 8          # hourly rate basis; the data matches it to the paisa
OVERTIME_MULTIPLIER = 2.0         # data dictionary: "Overtime pay (2x hourly rate)"
MISMATCH_SHARE = 0.01             # re-calculation checks: a gap above 1% ...
MISMATCH_RUPEES = 100.0           # ... and above Rs 100 (rounding is paise; normal rows are within Rs 1)
FIXED_JUMP_HIGH = 1.5             # fixed gross 50% above the person's usual (real raises are at most ~35%)
FIXED_JUMP_LOW = 1 / 1.5          # or a third below it
PF_SHARE_OF_FIXED = 0.048         # PF = 12% of basic (40% of fixed) = 4.8% of fixed pay earned, ...
PF_MONTHLY_CAP = 1800.0           # ... capped at Rs 1,800 (12% of the Rs 15,000 wage ceiling)

# Rule names in priority order: the first one that fires becomes the reason_code. A wrong input
# (a duplicate, a wrong fixed pay) comes before the totals that are wrong because of it.
REASONS = {
    "DUPLICATE_PAYMENT": "A second payslip for the same employee in the same month",
    "NEGATIVE_NET_PAY": "Deductions exceed gross pay",
    "ZERO_PAY": "Nothing is paid although the employee has payable days",
    "FIXED_PAY_JUMP": "Monthly fixed pay is far from this employee's usual fixed pay",
    "GROSS_ABOVE_NORM": "Gross pay is higher than fixed pay for the days paid plus overtime and variable pay",
    "GROSS_BELOW_EXPECTED": "Gross pay is lower than fixed pay for the days paid plus overtime and variable pay",
    "OVERTIME_ABOVE_CAP": "Overtime hours paid are above the 50-hour monthly cap",
    "OVERTIME_PAY_MISMATCH": "Overtime pay does not equal 2x the hourly rate for the hours paid",
    "PF_NOT_DEDUCTED": "No provident fund deducted although this employee normally pays it",
    "TOTALS_DO_NOT_ADD_UP": "Net pay is not gross minus deductions, or deductions do not add up",
    "STATISTICAL_OUTLIER": "Unusual combination of pay ratios versus all other payslips",
}
RULES = [code for code in REASONS if code != "STATISTICAL_OUTLIER"]
REQUIRED_RULES = ["DUPLICATE_PAYMENT", "NEGATIVE_NET_PAY", "ZERO_PAY"]   # the three the task asks for


# ------------------------------------------------------------------ helpers
def _share(a: pd.Series, b: pd.Series, fill: float = 0.0) -> pd.Series:
    """a / b where b > 0, else `fill` (avoids division by zero on zero-pay rows)."""
    return (a / b.where(b > 0)).fillna(fill)


def _miss(actual: pd.Series, expected: pd.Series, cap: float = 1.0) -> pd.Series:
    """|actual / expected - 1|, capped at `cap`: 0 when the payslip adds up, 1 for 'completely off'."""
    return _share((actual - expected).abs(), expected.abs(), fill=0.0).clip(upper=cap)


def _mismatch(actual: pd.Series, expected: pd.Series) -> pd.Series:
    """True when actual and expected differ by more than MISMATCH_SHARE and MISMATCH_RUPEES."""
    gap = (actual - expected).abs()
    return (gap > MISMATCH_RUPEES) & (gap > MISMATCH_SHARE * expected.abs())


# ------------------------------------------------------------------ reference ("usual" values per employee)
def employee_reference(df: pd.DataFrame) -> pd.DataFrame:
    """Each employee's usual fixed gross and PF (median over their months). No labels.

    Kept as its own table so the API (CX-08) can save it next to the model and score one payslip.
    Note: built from all months on file, which is right for a batch audit; live scoring would use
    only earlier months.
    """
    first_copy = df[~df.duplicated(["employee_id", "month"], keep="first")]
    ref = first_copy.groupby("employee_id").agg(
        usual_fixed_gross=("monthly_fixed_gross", "median"),
        usual_pf=("pf_employee", "median"),
        months_on_file=("month", "size"),
    )
    return ref


def known_payslips(df: pd.DataFrame) -> pd.Series:
    """The first payslip id for every (employee, month) already on file. The API (CX-08) uses it to see
    that a new payslip is a second payment for a month that was already paid."""
    first_copy = df[~df.duplicated(["employee_id", "month"], keep="first")]
    return first_copy.set_index(["employee_id", "month"])[KEY]


# ------------------------------------------------------------------ features
def payroll_features(df: pd.DataFrame, reference: pd.DataFrame | None = None,
                     known: pd.Series | None = None) -> pd.DataFrame:
    """Add re-calculated amounts and the ratio features. Uses no labels.

    reference = usual pay per employee (employee_reference); known = payslips already on file
    (known_payslips). Both default to "built from df itself" (batch audit)."""
    out = df.copy()
    month = pd.to_datetime(out["month"])
    days_in_month = month.dt.days_in_month
    fixed = out["monthly_fixed_gross"]
    gross = out["gross_pay"]

    # re-calculated ("expected") amounts: what a clerk with a calculator would get
    out["earned_fixed"] = fixed * out["payable_days"] / days_in_month
    hourly = fixed / HOURS_PER_MONTH
    out["expected_overtime_pay"] = OVERTIME_MULTIPLIER * hourly * out["overtime_hours_paid"]
    out["expected_gross"] = out["earned_fixed"] + out["overtime_pay"] + out["variable_pay"]
    parts = out[["pf_employee", "esi_employee", "professional_tax", "tds", "other_deductions"]].sum(axis=1)
    out["deductions_sum_of_parts"] = parts
    out["expected_net"] = gross - out["total_deductions"]

    # copies: the 2nd, 3rd ... payslip for the same employee and month, in the order of the run file
    out["copy_number"] = out.groupby(["employee_id", "month"]).cumcount() + 1
    if known is not None:   # a month already paid under a different payslip id is a copy too
        first_id = known.reindex(pd.MultiIndex.from_frame(out[["employee_id", "month"]])).to_numpy()
        already_paid = pd.notna(first_id) & (first_id != out[KEY].to_numpy())
        out["copy_number"] += already_paid.astype(int)
    out["dup_flag"] = (out["copy_number"] > 1).astype(int)

    # ratio features
    out["gross_vs_fixed"] = _share(gross, fixed)
    out["gross_vs_earned"] = _share(gross, out["earned_fixed"])
    out["gross_miss"] = _miss(gross, out["expected_gross"])
    out["ded_ratio"] = _share(out["total_deductions"], gross)
    out["net_ratio"] = _share(out["net_pay"], gross)
    out["net_miss"] = np.maximum(_share((out["net_pay"] - out["expected_net"]).abs(), gross),
                                 _share((out["total_deductions"] - parts).abs(), gross)).clip(upper=1.0)
    # nothing paid -> no gross to divide by: 1 if net is not gross - deductions, else 0
    out["net_miss"] = out["net_miss"].where(gross > 0, (out["net_pay"] != out["expected_net"]).astype(float))

    ref = employee_reference(df) if reference is None else reference
    usual = out[["employee_id"]].join(ref, on="employee_id")
    usual_fixed = usual["usual_fixed_gross"].fillna(fixed)        # unseen employee: compare with itself
    usual_pf = usual["usual_pf"].fillna(out["pf_employee"])
    out["usual_fixed_gross"] = usual_fixed
    out["usual_pf"] = usual_pf
    out["fixed_vs_own"] = _share(fixed, usual_fixed, fill=1.0)
    # expected PF for the days paid; 0 for people who do not pay PF (their usual PF is 0)
    pf_for_days = (PF_SHARE_OF_FIXED * out["earned_fixed"]).clip(upper=PF_MONTHLY_CAP)
    out["expected_pf"] = np.minimum(usual_pf, pf_for_days)
    out["pf_drop"] = (1 - _share(out["pf_employee"], out["expected_pf"], fill=1.0)).clip(lower=0.0, upper=1.0)

    has_ot = out["overtime_hours_paid"] > 0
    out["ot_pay_miss"] = _miss(out["overtime_pay"], out["expected_overtime_pay"]).where(
        has_ot, (out["overtime_pay"] > 0).astype(float))
    return out


def payroll_rules(f: pd.DataFrame) -> pd.DataFrame:
    """One True/False column per rule, in REASONS order (needs the columns from payroll_features)."""
    gross, net = f["gross_pay"], f["net_pay"]
    paid_something = gross > 0
    rules = pd.DataFrame(index=f.index)
    rules["DUPLICATE_PAYMENT"] = f["copy_number"] > 1
    rules["NEGATIVE_NET_PAY"] = net < 0
    rules["ZERO_PAY"] = (f["payable_days"] > 0) & ((net == 0) | (gross <= 0))
    rules["FIXED_PAY_JUMP"] = (f["fixed_vs_own"] >= FIXED_JUMP_HIGH) | (f["fixed_vs_own"] <= FIXED_JUMP_LOW)
    rules["GROSS_ABOVE_NORM"] = (gross > f["expected_gross"]) & _mismatch(gross, f["expected_gross"])
    rules["GROSS_BELOW_EXPECTED"] = paid_something & (gross < f["expected_gross"]) & _mismatch(gross, f["expected_gross"])
    rules["OVERTIME_ABOVE_CAP"] = f["overtime_hours_paid"] > OVERTIME_CAP_HOURS
    rules["OVERTIME_PAY_MISMATCH"] = _mismatch(f["overtime_pay"], f["expected_overtime_pay"])
    rules["PF_NOT_DEDUCTED"] = paid_something & (f["pf_employee"] == 0) & (f["usual_pf"] > 0)
    rules["TOTALS_DO_NOT_ADD_UP"] = (_mismatch(net, f["expected_net"])
                                     | _mismatch(f["total_deductions"], f["deductions_sum_of_parts"]))
    return rules[RULES]


# ------------------------------------------------------------------ detector
def isolation_forest(contamination: float = BASELINE_CONTAMINATION, seed: int = 42) -> IsolationForest:
    return IsolationForest(n_estimators=300, contamination=contamination, random_state=seed)


def detect(df: pd.DataFrame, contamination: float = BASELINE_CONTAMINATION, features: list[str] | None = None,
           seed: int = 42, reference: pd.DataFrame | None = None) -> pd.DataFrame:
    """Fit IsolationForest on the ratio features (no labels), apply the rules, and combine.

    Returns one row per payslip with: model_flag, model_score (0-1, higher = more unusual), one column
    per rule, rules_fired, rule_flag, flagged (rule OR model), reason_code, reason_text, priority,
    and the paid vs re-calculated gross (hooks for money at risk in CX-07).
    """
    feats = payroll_features(df, reference)
    cols = features or MODEL_FEATURES
    forest = isolation_forest(contamination, seed).fit(feats[cols])
    return apply_detector(df, forest, cols, feats=feats)


def apply_detector(df: pd.DataFrame, forest: IsolationForest, features: list[str] | None = None,
                   reference: pd.DataFrame | None = None, train_scores: np.ndarray | None = None,
                   known: pd.Series | None = None, feats: pd.DataFrame | None = None) -> pd.DataFrame:
    """Score payslips with an already-fitted forest + the rules (CX-08: the API loads the forest once)."""
    feats = payroll_features(df, reference, known) if feats is None else feats
    cols = features or MODEL_FEATURES
    raw = -forest.score_samples(feats[cols])                       # higher = easier to isolate = odder
    out = df[[KEY, "employee_id", "month"]].copy()
    out["model_score"] = score_percentile(raw, df.index, train_scores).round(4)
    out["model_flag"] = forest.predict(feats[cols]) == -1
    rules = payroll_rules(feats)
    out = out.join(rules)
    out["rules_fired"] = rules.apply(lambda r: "+".join(r.index[r.values]), axis=1)
    out["rule_flag"] = rules.any(axis=1)
    out["flagged"] = out["rule_flag"] | out["model_flag"]
    first_rule = rules.idxmax(axis=1).where(out["rule_flag"])
    out["reason_code"] = first_rule.fillna("STATISTICAL_OUTLIER").where(out["flagged"])
    out["reason_text"] = out["reason_code"].map(REASONS)
    out["gross_pay"] = df["gross_pay"]
    out["expected_gross"] = feats["expected_gross"].round(2)
    out["net_pay"] = df["net_pay"]
    # Review order: rule hits first (wrong by definition), then by how unusual the model finds the row.
    out["priority"] = out["rule_flag"].astype(int) + out["model_score"]
    return out


def model_only_flags(df: pd.DataFrame, features: list[str], contamination: float = BASELINE_CONTAMINATION,
                     seed: int = 42) -> pd.Series:
    """Just the forest (for comparisons): True for the rows it flags."""
    feats = payroll_features(df)
    forest = isolation_forest(contamination, seed).fit(feats[features])
    return pd.Series(forest.predict(feats[features]) == -1, index=df.index)


def to_sample_format(results: pd.DataFrame, scored_at: str) -> pd.DataFrame:
    """Same columns as the kit's sample_anomaly_results sheet. money_at_risk is filled in CX-07."""
    r = results[results["flagged"]].sort_values("priority", ascending=False).reset_index(drop=True)
    return pd.DataFrame({
        "result_id": [f"PAY-{i:04d}" for i in range(1, len(r) + 1)],
        "source_dataset": "payroll_monthly_features",
        "record_id": r[KEY], "employee_id": r["employee_id"], "period": r["month"],
        "anomaly_score": r["model_score"].where(~r["rule_flag"], 1.0).round(3),
        "flagged": "Y", "reason_code": r["reason_code"], "reason_text": r["reason_text"],
        "money_at_risk": np.nan, "model_version": MODEL_VERSION, "scored_at": scored_at,
    })


# ------------------------------------------------------------------ measurement (labels used HERE only)
def measure_against_labels(flagged_ids, labels: pd.DataFrame, catch_rate,
                           type_col: str = "anomaly_type") -> tuple[dict, pd.DataFrame]:
    """Overall catch_rate() plus recall per error type. `catch_rate` is the kit helper."""
    overall = catch_rate(flagged_ids, labels[KEY])
    flagged = set(flagged_ids)
    per_type = (labels.assign(caught=labels[KEY].isin(flagged))
                .groupby(type_col)["caught"].agg(injected="size", caught="sum"))
    per_type["recall"] = per_type["caught"] / per_type["injected"]
    return overall, per_type


def precision_by_reason(results: pd.DataFrame, labels: pd.DataFrame, type_col: str = "anomaly_type") -> pd.DataFrame:
    """Precision per reason code: of the payslips flagged with this reason, how many were real errors,
    and how many were the error type the reason points to (the most common true type)."""
    flagged = results[results["flagged"]].merge(labels[[KEY, type_col]], on=KEY, how="left")
    rows = []
    for code, grp in flagged.groupby("reason_code", sort=False):
        types = grp[type_col].dropna()
        top = types.mode().iat[0] if len(types) else "(none)"
        rows.append({"reason_code": code, "flags": len(grp), "real_errors": int(types.size),
                     "precision": types.size / len(grp), "matches_type": top,
                     "precision_for_that_type": float((grp[type_col] == top).mean())})
    order = {code: i for i, code in enumerate(REASONS)}
    return pd.DataFrame(rows).sort_values("reason_code", key=lambda s: s.map(order)).reset_index(drop=True)
