# CX-06 · Payroll Outlier Detector: Report

| | |
|---|---|
| **Task** | CX-06, Week 2 Day 6 · Module M2 Attendance & Payroll Intelligence |
| **Code** | [`cortexhr/payroll.py`](../cortexhr/payroll.py): payslip re-calculation, ratio features, rules, IsolationForest, sample-format output |
| **Notebook** | [`notebooks/06_payroll_anomalies.ipynb`](../notebooks/06_payroll_anomalies.ipynb), about 15 seconds |
| **Tests** | [`tests/test_payroll.py`](../tests/test_payroll.py): 21 tests (no labels needed); whole suite 102 passed |
| **Evidence** | [`cx06_metrics.md`](cx06_metrics.md) (per-type table) · [`cx06_rule_examples.md`](cx06_rule_examples.md) · [`cx06_column_guide.md`](cx06_column_guide.md) · [`cx06_flags_before_labels.csv`](cx06_flags_before_labels.csv) · [`cx06_payroll_flags.csv`](cx06_payroll_flags.csv) |

**Labels were never used for training.**
1. The detector was built, run and **frozen** first. All flags (benchmark forest, my forest, rules, final) were saved to `cx06_flags_before_labels.csv`.
2. Only then was `unlock_CX-06` opened and measured with the kit's `catch_rate()`.
3. The notebook checks that today's flags are identical to the frozen file.
4. Two tests show that label columns and payslip ids change nothing.

## 1. Results for each of the 8 error types (evidence)

| Error type (injected) | Caught by (reason code) | Precision of that reason | Recall: benchmark forest | Recall: my forest alone | Recall: rules + forest |
|---|---|---|---|---|---|
| DOUBLE_PAYMENT (15) | `DUPLICATE_PAYMENT` | 1.00 | **0%** | **0%** | 100% |
| WRONG_DECIMAL (15) | `GROSS_ABOVE_NORM` | 1.00 | 100% | 100% | 100% |
| MISSED_DEDUCTION (15) | `PF_NOT_DEDUCTED` | 1.00 | **7%** | 100% | 100% |
| ROLE_MISMATCH (15) | `FIXED_PAY_JUMP` | 1.00 | **0%** | 100% | 100% |
| OVERTIME_SPIKE (15) | `OVERTIME_ABOVE_CAP` (8) / `OVERTIME_PAY_MISMATCH` (7) | 1.00 | 80% | 100% | 100% |
| STALE_SALARY (12) | `GROSS_BELOW_EXPECTED` | 1.00 | **0%** | **67%** | 100% |
| NEGATIVE_NET (8) | `NEGATIVE_NET_PAY` | 1.00 | 100% | 100% | 100% |
| ZERO_PAY (5) | `ZERO_PAY` | 1.00 | 100% | 100% | 100% |
| **All 100** | + `STATISTICAL_OUTLIER` (103 flags, 0 real) | **0.49** overall | 41% | 81% | **100%** |

* **Recall per type** = of the injected errors of that type, the share flagged.
* **Precision per type** = of the payslips flagged *with the reason meant for that type*, the share that really had that error. Every rule reason points to exactly one error type.
* The forest gives no reason, so for the model alone only an overall precision exists.

![Recall by type](figures/cx06_recall_by_type.png)

## 2. Rules + model vs model alone

| Detector | Flagged | Caught (of 100) | Precision | Recall |
|---|---|---|---|---|
| Benchmark `anomaly_baselines` (IsolationForest 2.5% on 6 columns) | 184 | n/a | 0.217 | 0.400 |
| A · benchmark forest (my reproduction) | 184 | 41 | 0.223 | 0.410 |
| B · **my forest alone** (9 ratios, 2.5%) | 184 | 81 | 0.440 | 0.810 |
| C · the 3 required rules only (duplicate, negative, zero) | 28 | 28 | 1.000 | 0.280 |
| D · all rules only | 100 | 100 | 1.000 | 1.000 |
| **E · rules OR my forest (final)** | **203** | **100** | **0.493** | **1.000** |

* A matches the benchmark, which shows the measurement is set up correctly.
* **Better ratios double the model** (B vs A) at the same budget of 184 flags.
* **Rules + model (E) beat the model alone (B):** recall 0.81 → 1.00 and precision 0.44 → 0.49.
* **On this data the rules alone (D) are best.** Every flag the forest adds on top of the rules is a false alarm (103: big sales-incentive and bonus months, part months, overtime months). So the final output keeps two lists:

| List | Payslips (18 runs) | Per run | Real errors | Precision |
|---|---|---|---|---|
| **Fix before payment**: every rule hit | 100 | 5.6 | 100 | 1.00 |
| **Have a look**: forest-only flags, top 5 per run | 66 | 3.7 | 0 | 0.00 |

I keep the forest as a **safety net for error types nobody wrote a rule for**. The evidence: on its own it would still have caught 6 of the 8 types completely (column B above).

## 3. How the detector works

**Columns:** [`cx06_column_guide.md`](cx06_column_guide.md) explains all 23 columns. Some are **inputs** (fixed salary, days paid, overtime hours, variable pay) and the rest are **calculated** from them, so every payslip can be re-calculated from its own inputs:

| Pay rule (found in the unlabelled data) | Payslips that break it |
|---|---|
| gross = fixed x payable days / days in month + overtime pay + variable pay | 35 (0.48%) |
| overtime pay = 2 x (fixed / 208 h) x overtime hours | 16 (0.22%) |
| total deductions = PF + ESI + PT + TDS + other | 5 (0.07%) |
| net = gross - total deductions | 42 (0.57%) |

More than 99% of payslips add up to the rupee, so any gap is worth a look. Legitimate patterns to leave alone: 37 people never pay PF; professional tax is 0 below Rs 25,000 gross (a slab); raises lift fixed pay by up to about 35%.

**Ratio features** (each is about 1, or 0, on a normal payslip):

| Ratio | Meaning |
|---|---|
| `gross_vs_earned` | gross / fixed pay **for the days paid**. Unlike the benchmark's `gross_vs_fixed`, a joiner paid for 10 days is not odd (207 part months below 0.9 → 2). |
| `gross_miss` | how far gross is from the re-calculated gross, as a share (0 when it adds up) |
| `ded_ratio` | total deductions / gross. Above 1 means deductions are bigger than pay. |
| `net_ratio` | net / gross: the take-home share |
| `net_miss` | how far net is from gross minus deductions (and deductions from the sum of their parts) |
| `fixed_vs_own` | fixed pay / this person's usual (median) fixed pay |
| `pf_drop` | how much lower PF is than expected for the days paid (1 = missing). 0 for people who never pay PF. |
| `overtime_hours_paid` | overtime hours (cap 50) |
| `ot_pay_miss` | how far overtime pay is from 2 x hourly rate x hours |

**Rules** (the cause is listed before its symptoms; the first rule that fires becomes the reason):

| Reason code | Fires when | Threshold / why |
|---|---|---|
| `DUPLICATE_PAYMENT` | 2nd payslip for the same employee and month (run-file order) | by employee + month, **never by the id** |
| `NEGATIVE_NET_PAY` | net < 0 | wrong by definition |
| `ZERO_PAY` | net or gross = 0 with payable days > 0 | wrong by definition |
| `FIXED_PAY_JUMP` | fixed pay >= 1.5x or <= 0.67x the person's usual | raises reach about 1.35x; nothing between 1.45x and 2x |
| `GROSS_ABOVE_NORM` / `GROSS_BELOW_EXPECTED` | gross above / below the re-calculated gross | gap > 1% and > Rs 100 (normal gaps < Rs 1) |
| `OVERTIME_ABOVE_CAP` | overtime hours > 50 | data dictionary cap |
| `OVERTIME_PAY_MISMATCH` | overtime pay is not 2 x hourly rate x hours | same tolerance |
| `PF_NOT_DEDUCTED` | PF = 0 although the person's usual PF is above 0 | opt-outs left alone |
| `TOTALS_DO_NOT_ADD_UP` | net is not gross - deductions, or the deduction parts do not add up | same tolerance |

The thresholds are not on a knife edge (checked without labels):
* Tolerances from 0.5% / Rs 50 up to 2% / Rs 500 give the same 100 payslips.
* Any fixed-pay jump setting from 1.4x to 3x also gives the same payslips.

![Paid vs re-calculated gross](figures/cx06_paid_vs_recalculated.png)

**Model:** `IsolationForest(n_estimators=300, contamination=0.025, random_state=42)` on the 9 ratios, fitted on all 7,355 payslips without labels.
* 2.5% is the benchmark's budget, so the comparison is fair.
* It is also about **10 payslips per monthly run**.
* Forest-only flags get `STATISTICAL_OUTLIER`.
* Output follows the kit's `sample_anomaly_results` columns (`cx06_payroll_flags.csv`); `money_at_risk` is filled in CX-07.

## 4. Examples of flags the rules caught (evidence)

| Reason | Payslip | What the clerk sees | True type |
|---|---|---|---|
| `DUPLICATE_PAYMENT` | PI-D00008, EMP-0218, May 2025 | 2nd payslip for the month: net Rs 157,943 would be paid twice | DOUBLE_PAYMENT |
| `NEGATIVE_NET_PAY` | PI-000493, EMP-0209, May 2025 | TDS Rs 235,903 is more than gross Rs 193,443: net Rs -44,460 | NEGATIVE_NET |
| `ZERO_PAY` | PI-001866, EMP-0540, Aug 2025 | 31 payable days but gross Rs 0 (fixed pay Rs 37,945) | ZERO_PAY |
| `FIXED_PAY_JUMP` | PI-000388, EMP-0004, May 2025 | fixed pay Rs 322,208 vs usual Rs 103,938 (3.1x) | ROLE_MISMATCH |
| `GROSS_ABOVE_NORM` | PI-001855, EMP-0526, Aug 2025 | gross Rs 565,882 vs re-calculated Rs 56,588 (10x) | WRONG_DECIMAL |
| `GROSS_BELOW_EXPECTED` | PI-000585, EMP-0375, May 2025 | gross Rs 126,527 vs re-calculated Rs 143,781 (0.88x) | STALE_SALARY |
| `OVERTIME_ABOVE_CAP` | PI-000154, EMP-0302, Apr 2025 | 81 overtime hours (cap 50), overtime pay Rs 46,397 | OVERTIME_SPIKE |
| `OVERTIME_PAY_MISMATCH` | PI-000701, EMP-0535, May 2025 | overtime pay Rs 18,674 for 48 h; 2x rate gives Rs 14,005 | OVERTIME_SPIKE |
| `PF_NOT_DEDUCTED` | PI-000223, EMP-0412, Apr 2025 | PF Rs 0; this person's usual PF is Rs 1,800 | MISSED_DEDUCTION |

(The "PI-D" id is shown only as a result; no rule or feature reads the id. A test renames every id and gets the same duplicates.)

## 5. What the rules caught that the model missed

* **Against my forest: 19 errors.** All 15 DOUBLE_PAYMENT and 4 of 12 STALE_SALARY.
* **Against the benchmark forest: 59 errors.**
  * All 15 ROLE_MISMATCH: pay about 3x the usual looks like a senior salary.
  * All 15 DOUBLE_PAYMENT.
  * 14 of 15 MISSED_DEDUCTION: Rs 1,800 off a big payslip barely moves `ded_ratio`.
  * All 12 STALE_SALARY.
  * 3 of 15 OVERTIME_SPIKE.
* **The forest caught nothing the rules missed.**

![Forest score by type](figures/cx06_model_score_by_type.png)

## 6. Think for yourself: which type is hardest, and why would a person find it easy?

**DOUBLE_PAYMENT.** Both forests caught 0 of 15, even the benchmark, which had a `dup_flag` column. Every number on the copy is normal. Its median anomaly score is the **32nd percentile**, more normal than the average payslip. The mistake is not *in* the row; it is that **two rows exist**. A model that scores one payslip at a time cannot see that.

**A person finds it easy** because they read the payroll run as a list of *people*. The same name twice in one month jumps out at once, and "pay each person once a month" is a rule they already know. One line of code gives the detector the same view: count payslips per employee per month.

**Runner-up: STALE_SALARY.** Being 12% short looks like a few unpaid days, and the 4 my forest missed sit just under its flag line. A person who signed the raise letter knows at once that May's pay should not be *lower* than March's. The re-calculation rule gives the detector that memory.

**Lesson:** a model learns what is *rare*; a person knows what is *wrong*. A mistake that looks ordinary but means something wrong needs a rule.

## 7. Honest limits

* **The rules were written knowing the type list.** The kit's answer-key notes (read on Day 1) named the injected payroll error types, and my profiling in Step 2 looked at the same rows. So the rules' 1.00 / 1.00 is a **best case**. Detector A is the fully label-blind reference.
* **Synthetic payslips add up to the rupee.** Real payroll has arrears, mid-month revisions, reimbursements and manual adjustments that break the arithmetic legitimately. Precision would drop, and the rules would need a "known exceptions" list (for example "arrears paid this month").
* **"Usual" pay uses every month on file** (a batch audit). A live pre-payment check should compare only with earlier months. A **brand-new joiner** with a wrong salary in month 1 has no history; comparing with the role's typical pay (`role_id`) would cover that gap.
* The PF formula (4.8% of fixed earned, max Rs 1,800) and the 208-hour overtime basis were read from this data. A real company would take them from its payroll policy.
* **The forest's borderline catches depend on the library version.** These numbers come from scikit-learn 1.9.1, the same version as my laptop. On scikit-learn 1.7.2, with the same seed, the trees come out slightly different and the forest alone scores 0.45 / 0.83:
  * STALE_SALARY rises to 12 of 12;
  * MISSED_DEDUCTION falls to 13 of 15.

  Types that sit right on the 2.5% line can flip either way. The rules (100 / 100) and DOUBLE_PAYMENT (0 of 15 for the forest) do not move. That is one more reason to let rules decide what must be fixed before payment.

## 8. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What does `gross_miss` measure? | I re-calculate gross from the payslip's own inputs (fixed pay for the days paid + overtime + bonus). `gross_miss` is how far the paid gross is from that, as a share: 0 when it adds up. |
| Why ratios and not rupees? | Rs 2 lakh is normal for a director and absurd for an associate. Ratios put every payslip on the same scale. |
| Why did the forest miss every duplicate? | A copy of a normal payslip *is* a normal payslip. The problem is that there are two, and a forest looks at one row at a time. |
| Why keep the model if rules got everything? | Rules only catch what someone thought of. The forest alone still caught 6 of 8 types fully, so it is a safety net for new kinds of mistakes. Its flags go on a separate, short "have a look" list. |
| Did you train on the labels? | No. The flags were saved before the vault was opened, and tests show label columns and ids change nothing. Labels are only for measuring. |
