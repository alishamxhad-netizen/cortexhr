# Model Card: Payroll anomaly detector · `iforest-payroll-1.0` (CX-20)

| | |
|---|---|
| **Status** | **In use.** It serves `POST /v1/anomaly/payroll` and `/v1/anomaly/payroll/batch` (a whole run, up to 1,000 payslips), the console's *Payroll checks* tab and the chat's payroll-flag answers for HR |
| **Built in** | CX-06 (detector), CX-07 (reason codes, sentences, money at risk), CX-08 (saved bundle and API) |
| **Evidence** | [CX-06 report](../../reports/CX-06_payroll_anomaly_report.md) · [per-type metrics](../../reports/cx06_metrics.md) · [flags frozen before the labels](../../reports/cx06_flags_before_labels.csv) · [CX-07 report](../../reports/CX-07_reason_codes_report.md) · [money check](../../reports/cx07_money_check.md) · [CX-08 report](../../reports/CX-08_anomaly_api_report.md) |

## Purpose
Check every payslip of a payroll run **before payment** and flag likely errors. Each flag carries a reason code, one plain sentence and the **money at risk**, ranked so that the clerk fixes the proven errors first.

## Not for
* **Accusing anyone of fraud.** Most flags are clerical errors, and "please confirm" flags are often legitimate (a big incentive).
* **Holding a salary automatically.** A clerk decides every flag.
* **Payroll it was not built on:** other pay components, arrears or mid-month revisions (see the limits).

## Data
* **Training:** `payroll_monthly_features`, **7,355 payslips** for 528 employees, April 2025 to September 2026 (csv md5 `87f9af6b…`).
* **Labels:** `unlock_CX-06` holds 100 injected errors of 8 types. The vault was opened **only after** every flag had been frozen in `cx06_flags_before_labels.csv`, and the labels were used only to measure. Tests show that label columns and payslip ids change nothing.
* **Removed:** payslip ids are never inputs, so a duplicate is found by employee and month, not by id. No protected attribute is an input.

## Method
* **Re-calculation:** gross pay is re-calculated from the payslip's own inputs (fixed pay for the days paid, overtime, bonus), and so are overtime pay and net pay.
* **Features:** 9 ratios, about 1 (or 0) on a normal payslip, so that every salary level is on the same scale:
  * gross against earned pay, and how far gross misses the re-calculation;
  * deductions against gross, net against gross, and how far net misses the re-calculation;
  * fixed pay against the person's usual, and the drop in PF;
  * overtime hours paid, and how far overtime pay misses the re-calculation.
* **Rules:** 10 rules for what is wrong by definition, each with its own reason code: `DUPLICATE_PAYMENT`, `NEGATIVE_NET_PAY`, `ZERO_PAY`, `FIXED_PAY_JUMP`, `GROSS_ABOVE_NORM`, `GROSS_BELOW_EXPECTED`, `OVERTIME_ABOVE_CAP`, `OVERTIME_PAY_MISMATCH`, `PF_NOT_DEDUCTED`, `TOTALS_DO_NOT_ADD_UP`.
* **Model:** `IsolationForest(n_estimators=300, contamination=0.025, random_state=42)` on the ratios, without labels. A model-only flag gets `STATISTICAL_OUTLIER`, with a sentence naming the feature furthest from normal.
* **Final flag:** a rule fires **or** the forest flags the payslip. Flags come in two lists: "fix before payment" for rule hits, and "have a look" for forest-only flags. Each list is ranked by money at risk.
* **Money at risk:** a rule per reason. For a duplicate it is the net pay; for a wrong decimal, the gross above the re-calculated gross; for missed PF, the PF not deducted.

## Metrics
Measured against the 100 injected errors.

| Detector | Flagged | Precision | Recall |
|---|---|---|---|
| `anomaly_baselines` benchmark forest | n/a | 0.223 | 0.41 |
| My forest alone (9 ratios, 2.5%) | n/a | 0.440 | 0.81 |
| Rules alone | 100 | 1.00 | 1.00 |
| **Rules or forest (`iforest-payroll-1.0`)** | **203** | **0.493** | **1.00** |

* **Every one of the 8 error types is caught 100%,** and every rule reason points to exactly one type (precision 1.00 per reason).
  * The benchmark forest misses every DOUBLE_PAYMENT, ROLE_MISMATCH and STALE_SALARY.
  * The 103 forest-only flags are all false alarms: bonus, sales-incentive, part and overtime months. That is why they sit on the "have a look" list.
* **Money at risk:** Rs 2,14,75,737 estimated against Rs 2,15,21,684 truly at risk (-0.2%). Overtime money is a deliberate lower bound (-61% for that type).
* **Review order:** after 20 reviews, 79% of the real error money is found with "proven first, each list by money", against 68% in forest-score order. All of it is found after 100.
* **February 2026 run, through the API:** 418 payslips, **14 flagged, Rs 9,75,239 at risk**, in about 0.15 s.
* **Re-run on 20 Nov 2026:** the same tables (`cx20_evaluation_rerun.md`).

## Explanations
* **Every flag is one sentence a clerk understands:** plain words, rupees in Indian format, months spelled out, no "model", "score" or "outlier". Proven facts always carry a number.
* **Friend test (CX-07):** a Statistics student understood **20 of 20** sample flags without help. The sample covered every reason code that fired.
* **Worked example** (the API's example `payroll_decimal_slip.json`: payslip PI-001855, EMP-0526, August 2025): `GROSS_ABOVE_NORM`. "Gross pay of Rs 5,65,882 is 10 times what fixed pay, overtime and bonus add up to (Rs 56,588)." Money at risk: **Rs 5,09,293**.

## Fairness
* **No protected attribute** is an input, and none exists in the payroll data to measure group gaps with.
* **Who gets more false alarms:** people with variable pay, such as sales incentives, bonuses and overtime. Their flags are worded "please confirm it was approved", never as a finding, and they go on the "have a look" list.
* **Ratios, not rupees,** so a director's and an associate's payslips are judged on the same scale.

## Limits & risks
* **Best case:** the rules' 1.00 / 1.00 is a best case. The kit's notes named the injected types before the rules were written. The benchmark reproduction is the label-blind reference.
* **Payslips that add up exactly:** the synthetic payslips add up to the rupee. Real payroll has arrears, revisions and manual adjustments, which would need a "known exceptions" list.
* **"Usual" pay uses every month on file.** A live pre-payment check should use earlier months only.
* **New joiners:** a brand-new joiner has no history, so comparing with the role's typical pay would cover them.
* **Rates read from this data:** the PF formula (4.8% of fixed earned, at most Rs 1,800) and the 208-hour overtime basis. A real company would take them from its payroll policy.
* **The forest's borderline cases depend on the scikit-learn version.** On 1.7.2, the forest alone scores 0.45 / 0.83. The rules do not move.
* **Drift signs to watch:** the share of forest-only flags in a run (expect about 2.5%), and new pay components or policy changes (a new PF ceiling, a bonus month) that rules or ratios do not know.

## Version & owner
* **Version:** `iforest-payroll-1.0`, trained 2026-10-28 03:24:04 UTC (contamination 0.025, seed 42).
* **Libraries:** scikit-learn 1.9.1, pandas 3.0.6, numpy 2.5.4, Python 3.13.16.
* **Files:** `models/anomaly_payroll_v1.joblib` (560 KB); reason codes `reasons-1.0` in `models/reason_codes_v1.json`; entry `payroll` in `models/models_info.json`.
* **Owner:** Shamshad Ali · card written 20 Nov 2026.
