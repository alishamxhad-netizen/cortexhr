"""CX-07 · Explain every flag: a reason code, one plain sentence and the money at risk.

Output = the kit's official `sample_anomaly_results` columns, ranked by money at risk.

Two kinds of flag get two kinds of sentence:
* a RULE hit is wrong by definition, so the sentence states the fact with the numbers
  ("Tax deducted (Rs 2,35,903) is more than gross pay (Rs 1,93,443) ...");
* a MODEL-only flag is unusual, not proven wrong. The sentence names the signal that made the
  payslip or month unusual (the feature furthest from normal) and asks the clerk to confirm it.
  It never says "the model said so".

money_at_risk (payroll only, as in the sample; attendance flags do not move money by themselves):
the rupee gap between what was paid and what should have been paid. MONEY_RULES explains each one.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from cortexhr import anomaly as an
from cortexhr import payroll as pr

OFFICIAL_COLUMNS = ["result_id", "source_dataset", "record_id", "employee_id", "period", "anomaly_score",
                    "flagged", "reason_code", "reason_text", "money_at_risk", "model_version", "scored_at"]

# How money_at_risk is estimated for each payroll reason (and who would lose it).
MONEY_RULES = {
    "DUPLICATE_PAYMENT": ("the whole net pay of the second payslip", "company"),
    "NEGATIVE_NET_PAY": ("tax deducted above this employee's usual tax rate", "employee"),
    "ZERO_PAY": ("the take-home the employee should have got (re-calculated gross less usual deductions)", "employee"),
    "FIXED_PAY_JUMP": ("the difference from the usual fixed pay, for the days paid", "company"),
    "GROSS_ABOVE_NORM": ("gross paid minus re-calculated gross", "company"),
    "GROSS_BELOW_EXPECTED": ("re-calculated gross minus gross paid", "employee"),
    "OVERTIME_ABOVE_CAP": ("overtime pay above what 50 hours at double rate allow", "company"),
    "OVERTIME_PAY_MISMATCH": ("overtime paid minus 2 x hourly rate x hours", "company"),
    "PF_NOT_DEDUCTED": ("the provident fund that should have been deducted", "PF account / compliance"),
    "TOTALS_DO_NOT_ADD_UP": ("net pay minus (gross pay - deductions)", "company"),
    "STATISTICAL_OUTLIER": ("the rupee amount behind the unusual signal (e.g. the bonus), to verify", "to verify"),
}

# Words a payroll clerk should never have to decode in a reason sentence.
JARGON = ("model", "forest", "isolation", "anomaly", "outlier", "score", "ratio", "feature", "percentile",
          "contamination", "z-score", "nan", "none", "statistical")


# ------------------------------------------------------------------ formatting helpers
def inr(amount: float) -> str:
    """Indian-style rupees: 157943.2 -> 'Rs 1,57,943'."""
    value = int(abs(float(amount)) + 0.5)          # round half up (Python's round() rounds half to even)
    digits = str(value)
    tail, head = digits[-3:], digits[:-3]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return "Rs " + ",".join(groups + [tail])


def month_name(period: str) -> str:
    """'2025-05-01' -> 'May 2025'."""
    return pd.Timestamp(period).strftime("%B %Y")


def _num(x: float) -> str:
    """12.0 -> '12', 12.5 -> '12.5'."""
    return f"{x:g}"


def _count(n: float, word: str, plural: str | None = None) -> str:
    """_count(1, 'day') -> '1 day', _count(13, 'day') -> '13 days', _count(2.5, 'hour') -> '2.5 hours'."""
    return f"{_num(n)} {word if n == 1 else (plural or word + 's')}"


# ------------------------------------------------------------------ which signal made a row unusual?
def signal_stats(frame: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """What 'normal' looks like for each feature: its median and typical spread over all rows.
    Saved next to the model (CX-08) so one new row can be compared with the whole population."""
    med = frame[cols].median()
    q1, q3 = frame[cols].quantile(0.25), frame[cols].quantile(0.75)
    mad = (frame[cols] - med).abs().median() * 1.4826
    spread = pd.concat([(q3 - q1) / 1.349, mad], axis=1).max(axis=1)
    spread = spread.where(spread > 0, frame[cols].std()).replace(0, 1.0)
    return pd.DataFrame({"median": med, "spread": spread})


def strongest_signal(frame: pd.DataFrame, cols: list[str], stats: pd.DataFrame | None = None) -> pd.Series:
    """For each row, the feature furthest from normal (robust z-score: distance from the median in
    units of the typical spread). This maps the forest's 'unusual' into a nameable reason."""
    stats = signal_stats(frame, cols) if stats is None else stats
    z = (frame[cols] - stats["median"]).abs() / stats["spread"]
    return z.idxmax(axis=1)


def usual_values(frame: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Each employee's usual (median) value of cols over all their months, as usual_<col>, plus a row
    an.ALL_EMPLOYEES with the company medians for people with no history (saved for the API)."""
    table = frame.groupby("employee_id")[cols].median().add_prefix("usual_")
    table.loc[an.ALL_EMPLOYEES] = frame[cols].median().add_prefix("usual_")
    return table


def _with_usual(f: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    """Add the usual_* columns to every row (company medians for employees not in the table)."""
    joined = f[["employee_id"]].join(table, on="employee_id").drop(columns="employee_id")
    unknown = ~f["employee_id"].isin(table.index)
    joined.loc[unknown, :] = table.loc[[an.ALL_EMPLOYEES] * int(unknown.sum())].to_numpy()
    return f.join(joined)


# ------------------------------------------------------------------ payroll
def payroll_usual(pay: pd.DataFrame) -> pd.DataFrame:
    """Each employee's usual tax rate, deduction share and take-home (used for money at risk)."""
    paid = pay["gross_pay"] > 0
    frame = pd.DataFrame({"employee_id": pay["employee_id"],
                          "tds_rate": (pay["tds"] / pay["gross_pay"]).where(paid),
                          "ded_ratio": (pay["total_deductions"] / pay["gross_pay"]).where(paid),
                          "net": pay["net_pay"]})
    return usual_values(frame, ["tds_rate", "ded_ratio", "net"])


def _payroll_context(pay: pd.DataFrame, bundle: dict | None = None) -> pd.DataFrame:
    """Payslips + features + usual values. bundle = values saved at training time (API); None = batch."""
    if bundle is None:
        f = _with_usual(pr.payroll_features(pay), payroll_usual(pay))
    else:
        f = _with_usual(pr.payroll_features(pay, bundle["reference"], bundle["known_payslips"]), bundle["usual"])
    f["usual_tds_rate"] = f["usual_tds_rate"].fillna(0.0)
    f["usual_ded_ratio"] = f["usual_ded_ratio"].fillna(0.0)
    f["period"] = f["month"].astype(str).str[:10]
    return f


def payroll_money(f: pd.DataFrame, code: str, driver: str | None = None) -> pd.Series:
    """money_at_risk for one reason code (rows of the payroll context frame)."""
    days_share = f["payable_days"] / pd.to_datetime(f["month"]).dt.days_in_month
    hourly = f["monthly_fixed_gross"] / pr.HOURS_PER_MONTH
    if code == "DUPLICATE_PAYMENT":
        return f["net_pay"].clip(lower=0)
    if code == "NEGATIVE_NET_PAY":
        return (f["tds"] - f["usual_tds_rate"] * f["gross_pay"]).clip(lower=0)
    if code == "ZERO_PAY":
        return (f["expected_gross"] * (1 - f["usual_ded_ratio"]) - f["net_pay"]).clip(lower=0)
    if code == "FIXED_PAY_JUMP":
        return (f["monthly_fixed_gross"] - f["usual_fixed_gross"]).abs() * days_share
    if code in ("GROSS_ABOVE_NORM", "GROSS_BELOW_EXPECTED"):
        return (f["gross_pay"] - f["expected_gross"]).abs()
    if code == "OVERTIME_ABOVE_CAP":
        allowed = pr.OVERTIME_MULTIPLIER * hourly * f["overtime_hours_paid"].clip(upper=pr.OVERTIME_CAP_HOURS)
        return (f["overtime_pay"] - allowed).clip(lower=0)
    if code == "OVERTIME_PAY_MISMATCH":
        return (f["overtime_pay"] - f["expected_overtime_pay"]).abs()
    if code == "PF_NOT_DEDUCTED":
        return (f["expected_pf"] - f["pf_employee"]).clip(lower=0)
    if code == "TOTALS_DO_NOT_ADD_UP":
        return (f["net_pay"] - f["expected_net"]).abs()
    if code == "STATISTICAL_OUTLIER":
        return {
            # the extra pay named in the sentence: the bonus, or the overtime if that is bigger
            "gross_vs_earned": np.where((f["variable_pay"] >= f["overtime_pay"]) & (f["variable_pay"] > 0),
                                        f["variable_pay"], f["overtime_pay"]),
            "ded_ratio": (f["total_deductions"] - f["usual_ded_ratio"] * f["gross_pay"]).abs(),
            "net_ratio": (f["total_deductions"] - f["usual_ded_ratio"] * f["gross_pay"]).abs(),
            "fixed_vs_own": (f["monthly_fixed_gross"] - f["usual_fixed_gross"]).abs() * days_share,
            "overtime_hours_paid": f["overtime_pay"],
            "pf_drop": (f["expected_pf"] - f["pf_employee"]).clip(lower=0),
            "gross_miss": (f["gross_pay"] - f["expected_gross"]).abs(),
            "net_miss": (f["net_pay"] - f["expected_net"]).abs(),
            "ot_pay_miss": (f["overtime_pay"] - f["expected_overtime_pay"]).abs(),
        }.get(driver, (f["net_pay"] - f["usual_net"]).abs())
    raise ValueError(f"unknown payroll reason {code}")


def payroll_sentence(r: pd.Series) -> str:
    """One plain sentence for one flagged payslip (r = a row of the payroll context + reason_code)."""
    code, month = r["reason_code"], month_name(r["period"])
    gross, net, exp_gross = r["gross_pay"], r["net_pay"], r["expected_gross"]
    if code == "DUPLICATE_PAYMENT":
        return f"This is a second payslip for {r['employee_id']} for {month}, so net pay of {inr(net)} would be paid twice."
    if code == "NEGATIVE_NET_PAY":
        return (f"Tax deducted ({inr(r['tds'])}) is more than gross pay ({inr(gross)}), "
                f"so take-home pay is minus {inr(net)}.")
    if code == "ZERO_PAY":
        return (f"Nothing was paid for {month} although {_count(r['payable_days'], 'day')} "
                f"{'is' if r['payable_days'] == 1 else 'are'} payable at a fixed pay of {inr(r['monthly_fixed_gross'])} a month.")
    if code == "FIXED_PAY_JUMP":
        times = r["monthly_fixed_gross"] / r["usual_fixed_gross"]
        if times >= 1:
            return (f"Fixed pay of {inr(r['monthly_fixed_gross'])} is {times:.1f} times "
                    f"this employee's usual {inr(r['usual_fixed_gross'])}.")
        return (f"Fixed pay of {inr(r['monthly_fixed_gross'])} is {1 - times:.0%} below "
                f"this employee's usual {inr(r['usual_fixed_gross'])}.")
    if code == "GROSS_ABOVE_NORM":
        times = gross / exp_gross if exp_gross > 0 else np.inf
        if times >= 1.5:
            return (f"Gross pay of {inr(gross)} is {times:.0f} times what fixed pay, overtime and bonus "
                    f"add up to ({inr(exp_gross)}).")
        return (f"Gross pay of {inr(gross)} is {inr(gross - exp_gross)} more than fixed pay, overtime and bonus "
                f"add up to ({inr(exp_gross)}).")
    if code == "GROSS_BELOW_EXPECTED":
        return (f"Gross pay of {inr(gross)} is {1 - gross / exp_gross:.0%} less than fixed pay for the "
                f"{_count(r['payable_days'], 'paid day')} ({inr(exp_gross)}), with nothing else to explain it.")
    if code == "OVERTIME_ABOVE_CAP":
        return (f"{_count(r['overtime_hours_paid'], 'overtime hour')} were paid ({inr(r['overtime_pay'])}), "
                f"but the monthly cap is {pr.OVERTIME_CAP_HOURS} hours.")
    if code == "OVERTIME_PAY_MISMATCH":
        return (f"Overtime pay of {inr(r['overtime_pay'])} for {_count(r['overtime_hours_paid'], 'hour')} "
                f"should be {inr(r['expected_overtime_pay'])} at double the hourly rate.")
    if code == "PF_NOT_DEDUCTED":
        return (f"No provident fund was deducted, although this employee normally pays "
                f"{inr(r['usual_pf'])} a month.")
    if code == "TOTALS_DO_NOT_ADD_UP":
        return (f"Net pay of {inr(net)} is not gross pay ({inr(gross)}) minus deductions "
                f"({inr(r['total_deductions'])}).")
    # STATISTICAL_OUTLIER: name the unusual signal and ask for a check
    driver = r["driver"]
    if driver == "gross_vs_earned":
        times = gross / r["earned_fixed"] if r["earned_fixed"] > 0 else np.inf
        if r["variable_pay"] >= r["overtime_pay"] and r["variable_pay"] > 0:
            kind = r["variable_pay_type"] if isinstance(r["variable_pay_type"], str) and r["variable_pay_type"] else "variable pay"
            what = f"A {kind.lower()} of {inr(r['variable_pay'])}"
            check = "please confirm it was approved"
        else:
            what = f"Overtime of {inr(r['overtime_pay'])}"
            check = "please confirm the hours"
        return f"{what} makes gross pay {inr(gross)}, {times:.1f} times fixed pay for the days paid; {check}."
    if driver in ("ded_ratio", "net_ratio"):
        direction = "more" if r["ded_ratio"] > r["usual_ded_ratio"] else "less"
        return (f"Deductions take {r['ded_ratio']:.0%} of gross pay ({inr(r['total_deductions'])} of {inr(gross)}), "
                f"{direction} than this employee's usual {r['usual_ded_ratio']:.0%}; please check the tax deducted.")
    if driver == "fixed_vs_own":
        change = r["monthly_fixed_gross"] / r["usual_fixed_gross"] - 1
        return (f"Fixed pay of {inr(r['monthly_fixed_gross'])} is {abs(change):.0%} "
                f"{'above' if change > 0 else 'below'} this employee's usual {inr(r['usual_fixed_gross'])}; "
                f"please confirm the pay change.")
    if driver == "overtime_hours_paid":
        return (f"{_count(r['overtime_hours_paid'], 'overtime hour')} ({inr(r['overtime_pay'])}) is far more than "
                f"on most payslips; please confirm the hours.")
    if driver == "pf_drop":
        return (f"Provident fund of {inr(r['pf_employee'])} is lower than the {inr(r['expected_pf'])} expected "
                f"for the days paid; please check it.")
    return (f"Take-home pay of {inr(net)} is far from this employee's usual {inr(r['usual_net'])}; "
            f"please check this payslip.")


NOT_FLAGGED_TEXT = "Nothing unusual was found."


def explain_payroll(pay: pd.DataFrame, results: pd.DataFrame | None = None, bundle: dict | None = None,
                    only_flagged: bool = True) -> pd.DataFrame:
    """Every flagged payslip with reason_code, reason_text, money_at_risk and ranking helpers.

    bundle: values saved at training time (CX-08 API); only_flagged=False also returns the normal rows."""
    results = pr.detect(pay) if results is None else results
    f = _payroll_context(pay, bundle).join(results[["model_score", "rule_flag", "flagged", "reason_code"]])
    stats = None if bundle is None else bundle["signal_stats"]
    f["driver"] = strongest_signal(f, pr.MODEL_FEATURES, stats).where(f["reason_code"] == "STATISTICAL_OUTLIER")
    f = f[f["flagged"]].copy() if only_flagged else f.copy()
    f["money_at_risk"] = np.nan
    for code, idx in f.groupby("reason_code").groups.items():
        if code == "STATISTICAL_OUTLIER":
            for driver, didx in f.loc[idx].groupby("driver").groups.items():
                f.loc[didx, "money_at_risk"] = payroll_money(f.loc[didx], code, driver)
        else:
            f.loc[idx, "money_at_risk"] = payroll_money(f.loc[idx], code)
    f["money_at_risk"] = f["money_at_risk"].round(2)
    f["reason_text"] = NOT_FLAGGED_TEXT
    if f["flagged"].any():
        f.loc[f["flagged"], "reason_text"] = f[f["flagged"]].apply(payroll_sentence, axis=1)
    f["who_loses"] = f["reason_code"].map({k: v[1] for k, v in MONEY_RULES.items()})
    usual_pay = f["usual_fixed_gross"].where(f["usual_fixed_gross"] > 0)
    f["share_of_usual_pay"] = (f["money_at_risk"] / usual_pay).round(4)
    return pd.DataFrame({
        "source_dataset": "payroll_monthly_features", "record_id": f[pr.KEY], "employee_id": f["employee_id"],
        "flagged": f["flagged"],
        "period": f["period"], "anomaly_score": f["model_score"].where(~f["rule_flag"], 1.0).round(3),
        "reason_code": f["reason_code"], "reason_text": f["reason_text"], "money_at_risk": f["money_at_risk"],
        "model_version": pr.MODEL_VERSION, "rule_flag": f["rule_flag"], "model_score": f["model_score"],
        "signal": f["driver"], "who_loses": f["who_loses"], "share_of_usual_pay": f["share_of_usual_pay"],
    })


# ------------------------------------------------------------------ attendance
ATTENDANCE_USUAL = ["hours_per_present_day", "half_days_unpaid", "overtime_hours", "covered_ratio", "late_per_present_day"]


def attendance_usual(att: pd.DataFrame) -> pd.DataFrame:
    """Each employee's usual hours, unpaid half days, overtime, presence and lateness (for the sentences)."""
    return usual_values(an.attendance_features(att), ATTENDANCE_USUAL)


def _attendance_context(att: pd.DataFrame, bundle: dict | None = None) -> pd.DataFrame:
    """Months + features + usual values. bundle = values saved at training time (API); None = batch."""
    if bundle is None:
        f = an.attendance_features(att)
        f = _with_usual(f, usual_values(f, ATTENDANCE_USUAL))
    else:
        f = _with_usual(an.attendance_features(att, bundle["reference"]), bundle["usual"])
    f["period"] = f["month"].astype(str).str[:10]
    return f


def attendance_sentence(r: pd.Series) -> str:
    """One plain sentence for one flagged employee-month."""
    code, month = r["reason_code"], month_name(r["period"])
    if code == "NO_ATTENDANCE":
        return (f"No attendance was recorded in {month} and the {_num(r['scheduled_days'])} scheduled days "
                f"are not covered by paid leave.")
    if code == "IMPOSSIBLE_HOURS":
        h = r["hours_per_present_day"]
        if h > an.MAX_PLAUSIBLE_HOURS:
            return f"An average of {h:.1f} hours a day for every day present in {month} is not humanly possible."
        return f"An average of only {h:.1f} hours a day for the days present in {month} is too short to be real."
    if code == "LONG_UNPAID_ABSENCE":
        return f"{_count(r['longest_unpaid_streak_days'], 'working day')} in a row were unpaid absence in {month}."
    if code == "FREQUENT_LATE":
        return f"Late {_count(r['late_arrivals'], 'time')} in {_count(r['present_days'], 'day')} present in {month}."
    # PATTERN_SHIFT: name the unusual signal and ask for a check
    driver = r["driver"]
    if driver in ("hours_per_present_day", "hours_shift_vs_own"):
        return (f"Worked an average of {r['hours_per_present_day']:.1f} hours a day present, against a usual "
                f"{r['usual_hours_per_present_day']:.1f} for this employee; please check the time records.")
    if driver == "half_days_unpaid":
        return (f"{_count(r['half_days_unpaid'], 'unpaid half day')} in {month}, against a usual "
                f"{_num(r['usual_half_days_unpaid'])}; please check the leave records.")
    if driver == "overtime_hours":
        return (f"{_count(r['overtime_hours'], 'overtime hour')} in {month}, against a usual "
                f"{_num(r['usual_overtime_hours'])}; please confirm they were approved.")
    if driver in ("presence_ratio", "covered_ratio", "covered_drop_vs_own"):
        return (f"Present or on paid leave on {r['covered_ratio']:.0%} of scheduled days in {month}, against a "
                f"usual {r['usual_covered_ratio']:.0%}; please check the attendance records.")
    if driver in ("unpaid_ratio", "longest_unpaid_streak_days"):
        return (f"{_num(r['unpaid_absence_days'])} of {_count(r['scheduled_days'], 'scheduled day')} were unpaid "
                f"absence in {month}; please check the leave records.")
    if driver in ("late_per_present_day", "late_jump_vs_own"):
        return (f"Late on {r['late_per_present_day']:.0%} of days present in {month} "
                f"({_num(r['late_arrivals'])} of {_num(r['present_days'])}), against a usual "
                f"{r['usual_late_per_present_day']:.0%}; please check the time records.")
    return f"Attendance in {month} is very different from this employee's usual month; please check the records."


def explain_attendance(att: pd.DataFrame, results: pd.DataFrame | None = None, bundle: dict | None = None,
                       only_flagged: bool = True) -> pd.DataFrame:
    """Every flagged employee-month with reason_code and reason_text (no money: attendance rows).

    bundle: values saved at training time (CX-08 API); only_flagged=False also returns the normal rows."""
    results = an.detect(att) if results is None else results
    f = _attendance_context(att, bundle).join(results[["model_score", "rule_flag", "flagged", "reason_code"]])
    stats = None if bundle is None else bundle["signal_stats"]
    f["driver"] = strongest_signal(f, an.MODEL_FEATURES, stats).where(f["reason_code"] == "PATTERN_SHIFT")
    f = f[f["flagged"]].copy() if only_flagged else f.copy()
    f["reason_text"] = NOT_FLAGGED_TEXT
    if f["flagged"].any():
        f.loc[f["flagged"], "reason_text"] = f[f["flagged"]].apply(attendance_sentence, axis=1)
    return pd.DataFrame({
        "source_dataset": "attendance_monthly_features", "record_id": f["attendance_feature_id"],
        "employee_id": f["employee_id"], "flagged": f["flagged"], "period": f["period"],
        "anomaly_score": f["model_score"].where(~f["rule_flag"], 1.0).round(3),
        "reason_code": f["reason_code"], "reason_text": f["reason_text"], "money_at_risk": np.nan,
        "model_version": an.MODEL_VERSION, "rule_flag": f["rule_flag"], "model_score": f["model_score"],
        "signal": f["driver"], "who_loses": np.nan, "share_of_usual_pay": np.nan,
    })


# Which sentence template each signal uses (for picking a varied friend-test sample).
SIGNAL_FAMILY = {
    "gross_vs_earned": "extra pay", "ded_ratio": "deductions", "net_ratio": "deductions", "fixed_vs_own": "fixed pay",
    "overtime_hours_paid": "overtime", "pf_drop": "provident fund",
    "hours_per_present_day": "hours", "hours_shift_vs_own": "hours", "half_days_unpaid": "half days",
    "overtime_hours": "overtime", "presence_ratio": "presence", "covered_ratio": "presence",
    "covered_drop_vs_own": "presence", "unpaid_ratio": "unpaid days", "longest_unpaid_streak_days": "unpaid days",
    "late_per_present_day": "late", "late_jump_vs_own": "late",
}


# ------------------------------------------------------------------ ranking and the official table
RANK_ORDER = [  # (column, descending?)  money first; the rest only break ties
    ("money_at_risk", True),        # 1. more rupees at risk first
    ("share_of_usual_pay", True),   # 2. same money: the bigger hit relative to the person's pay
    ("rule_flag", True),            # 3. a proven error before a "please check"
    ("anomaly_score", True),        # 4. then the more unusual one
    ("period", True),               # 5. then the most recent month (still fixable before the next run)
    ("record_id", False),           # 6. finally a fixed order, so the ranking is repeatable
]


def rank_flags(explained: pd.DataFrame) -> pd.DataFrame:
    """Sort by money at risk (blank money last), breaking ties with RANK_ORDER, and number the rows.
    When normal (not flagged) rows are included, as in the API, they come after every flag."""
    order = ([("flagged", True)] if "flagged" in explained else []) + RANK_ORDER
    ranked = explained.drop(columns="rank", errors="ignore")
    ranked = ranked.sort_values([c for c, _ in order], ascending=[not d for _, d in order],
                                na_position="last", kind="stable")
    ranked = ranked.reset_index(drop=True)
    ranked.insert(0, "rank", np.arange(1, len(ranked) + 1))
    return ranked


def official_table(explained: pd.DataFrame, scored_at: str) -> pd.DataFrame:
    """Exactly the sample_anomaly_results columns, ranked by money at risk."""
    ranked = rank_flags(explained)
    flagged = ranked["flagged"].map({True: "Y", False: "N"}) if "flagged" in ranked else "Y"
    out = ranked.assign(result_id=[f"AN-{i:04d}" for i in ranked["rank"]], flagged=flagged, scored_at=scored_at)
    return out[OFFICIAL_COLUMNS]


def explain_all(att: pd.DataFrame, pay: pd.DataFrame, att_results=None, pay_results=None) -> pd.DataFrame:
    """Attendance + payroll flags, explained and ranked (with the helper columns)."""
    both = pd.concat([explain_attendance(att, att_results), explain_payroll(pay, pay_results)], ignore_index=True)
    return rank_flags(both)


def friend_test_sample(ranked: pd.DataFrame, n: int = 20) -> pd.DataFrame:
    """n flags for the 'show a friend' test: every reason code at least once, then every kind of
    'please check' sentence, then the highest money at risk. Returned in rank order."""
    family = ranked["signal"].map(SIGNAL_FAMILY).fillna("-")
    picked = list(ranked.groupby("reason_code", sort=False).head(1).index)
    for idx in ranked.assign(family=family).groupby(["reason_code", "family"], sort=False).head(1).index:
        if len(picked) >= n:
            break
        if idx not in picked:
            picked.append(idx)
    picked += [i for i in ranked.index if i not in picked][: max(0, n - len(picked))]
    return ranked.loc[sorted(picked[:n], key=lambda i: ranked.loc[i, "rank"])]


# ------------------------------------------------------------------ checks used by the tests and the notebook
def sentence_problems(text: str) -> list[str]:
    """Why a reason sentence might confuse a clerk (empty list = fine)."""
    problems = []
    words = text.split()
    if not text[:1].isupper() and not text[:1].isdigit():
        problems.append("does not start with a capital letter or number")
    if not text.endswith("."):
        problems.append("does not end with a full stop")
    if sum(1 for i, ch in enumerate(text) if ch in ".!?" and (i == len(text) - 1 or text[i + 1] == " ")) != 1:
        problems.append("is not exactly one sentence")
    if len(words) > 32:
        problems.append(f"is long ({len(words)} words)")
    lowered = text.lower()
    jargon = [w for w in JARGON if f" {w}" in f" {lowered}" or lowered.startswith(w)]
    if jargon:
        problems.append("uses jargon: " + ", ".join(jargon))
    return problems
