# CX-02 · Reusable Feature Pipeline: Report

| | |
|---|---|
| **Task** | CX-02, Week 1 Day 2 · Module M1 Data Foundations & Baselines |
| **Deliverable** | [`cortexhr/features.py`](../cortexhr/features.py) → `build_pipeline()` |
| **Walkthrough** | [`notebooks/02_feature_pipeline.ipynb`](../notebooks/02_feature_pipeline.ipynb) |
| **Tests** | [`tests/test_features.py`](../tests/test_features.py): 20 tests ([output](cx02_pytest_output.txt)); whole suite 45 passed |
| **Data** | `attrition_dataset` (2,383 rows after de-duplication), `attendance_monthly_features` (7,339 employee-months), `payroll_monthly_features` (7,355) |

## 1. Summary

* **`build_pipeline()` turns raw rows into model-ready numbers.** It takes rows in the shape of `attrition_dataset` *or* `attrition_scoring_2026` and returns **139 numeric columns with no blanks**.
* **No leakage enters:**
  * The first step removes the target and all 6 leakage columns.
  * Every remaining column is on an explicit allow-list.
  * The attendance and payroll join only looks at months **on or before each row's `observation_date`**.
* **3-row test passes:** three awkward raw rows come out as 3 × 139 finite numbers. The output is identical when the target is flipped or removed.
* **New HR feature:** `raise_overdue_band`. In the training split, people more than 18 months past their last raise left at **32% vs 11%** for people on cycle.
* **Sanity check:** pipeline + logistic regression reaches ROC-AUC **0.711** under 5-fold CV (benchmark 0.713). No suspicious jump.

## 2. Column decisions (from the CX-01 audit)

| Decision | Columns | Treatment |
|---|---|---|
| **Never an input** | `left_within_12m` (target) + 6 leakage columns | removed by the `guard` step |
| **Not a feature** | `row_id`, `employee_id`, `observation_date`, `source` | dropped; `employee_id` + `observation_date` only drive the history join |
| **Keep: numbers (25)** | tenure, experience, commute, pay (as `log_annual_fixed_pay`), comp_ratio, raises, promotions, rating, engagement, manager changes, training, 3-month attendance, leave, dept prior rate … | median-fill + "was missing" column, then StandardScaler |
| **Keep: 0/1 flags (2)** | `never_promoted`, `underpaid_and_overdue` | passed through |
| **Keep: text (7)** | department, role, location, work mode, employment type, education, `raise_overdue_band` | fill "Unknown", then one-hot (categories with < 10 rows grouped as *infrequent*; unseen categories at scoring time are tolerated) |
| **New: history (6)** | attendance & payroll summaries (section 3) | median-fill, then StandardScaler (no "was missing" column, see §3) |

## 3. Attendance and payroll: how each employee is summarised

The monthly sheets have **one row per employee per month**, from Apr 2025 to Sep 2026. Each attrition row is summarised from the months **ending at its own observation date**:

| New column | Source | Window (for 30 Sep 2025) | Meaning |
|---|---|---|---|
| `hist_unpaid_absence_days_3m` | attendance | Jul–Sep 2025 | unpaid days off |
| `hist_longest_unpaid_streak_3m` | attendance | Jul–Sep 2025 | longest run of consecutive unpaid absence |
| `hist_attendance_trend` | attendance | Jul–Sep minus Apr–Jun | negative = attendance falling |
| `hist_lop_days_3m` | payroll | Jul–Sep 2025 | loss-of-pay days |
| `hist_bonus_months_6m` | payroll | Apr–Sep 2025 | months that included a bonus or incentive |
| `hist_bonus_share_6m` | payroll | Apr–Sep 2025 | variable pay ÷ fixed pay |

**The trap I avoided.** Leavers disappear from the monthly sheets after they exit. Counting "months on record" *without* a date cutoff therefore predicts leaving with **one-column CV ROC-AUC 0.96** (leavers 11.0 months, stayers 17.7). With the cutoff, every history column scores only **0.52–0.62** alone. That is realistic signal and no leak. A unit test also proves it: poisoning months *after* the observation date leaves the features unchanged.

**Other decisions:**
* **Window check:** my Jul–Sep 2025 attendance average matches the table's own `attendance_rate_3m` (median difference 0.0014). The window is right, so I did not duplicate those columns and added only new information.
* **Double payments:** 15 employee-months appear twice in payroll. The pipeline keeps one row per employee-month, so a double payment cannot double someone's bonus.
* **Rows without history:** the 2,000 `historical_extension` rows have no monthly data (their observation dates are before Apr 2025). They get the training median. I deliberately did **not** add a "history was missing" column, because it would just say "this is a historical_extension row", a provenance flag rather than something about the person.
* **Scoring 2026:** the same code picks Jul–Sep 2026 for the 430 active employees (observation date 30 Sep 2026). All of them have history.

## 4. The pipeline

```
raw rows ─► guard ─► clean ─► history ─► engineer ─► preprocess ─► model-ready numbers
```

| Step | Class | Learns in `fit` (training rows only) |
|---|---|---|
| `guard` | `ColumnGuard` | nothing. Drops the target + leakage columns and raises a clear error if a needed column is missing |
| `clean` | `RowCleaner` → `cleaning.fix_values()` | **median pay midpoint per role** (to catch salary typos on any later row) |
| `history` | `HistoryFeatures` | loads the monthly sheets (point-in-time summaries in `transform`) |
| `engineer` | `FeatureEngineer` | nothing (stateless HR rules) |
| `preprocess` | `ColumnTransformer` | **medians, means, standard deviations, category lists** |

`clean_attrition()` from CX-01 now calls the same `fix_values()` function. The audit and the pipeline therefore share one set of cleaning rules, with no copy-pasted preprocessing.

## 5. The 3-row test (evidence)

Pipeline fitted on 2,380 rows; the three rows were **held out** so they behave like new people.

| employee_id | Hard case | What the pipeline did |
|---|---|---|
| `EMP-0433` | salary typo: ₹1,86,71,760 with a normal comp_ratio | pay corrected to ₹18,67,176 using the role midpoints learned in `fit` |
| `EMP-0614` | **left**; blank engagement; city "Bangalore" | → `Bengaluru`; engagement median-filled + missing-indicator = 1 |
| `HIST-0770` | wfh_share_3m = -0.096; blank commute; no monthly history | clipped to 0; commute and 6 history columns median-filled |

| Check | Result |
|---|---|
| 3 rows out | ✅ |
| every column numeric | ✅ |
| no blanks | ✅ |
| all values finite | ✅ |
| no target / leakage / id column in output | ✅ |
| same output when the target is flipped | ✅ |
| same output when target + leakage columns are removed | ✅ |

Full output: [`cx02_three_row_test.md`](cx02_three_row_test.md) · [`cx02_three_row_output.csv`](cx02_three_row_output.csv) · pytest: [`cx02_pytest_output.txt`](cx02_pytest_output.txt)

## 6. New feature an HR manager would find sensible

**`raise_overdue_band`**: *on cycle (0–12 months)* · *overdue (13–18)* · *long overdue (18+)* since the last raise.

| Band (training split) | Employees | Share who left |
|---|---|---|
| on cycle (0–12m) | 1,275 | 11.1% |
| overdue (13–18m) | 328 | 12.8% |
| long overdue (18m+) | 303 | **31.7%** |

**Why it might help:**
* HR already thinks in annual appraisal cycles, so "long overdue for a raise" is a reason a manager can act on.
* As a band, a linear model can treat "a bit late" and "very late" differently. A raw month count assumes every month adds the same risk.
* The cut-offs come from HR policy (12-month cycle), not from tuning on the target.

Companion features: `underpaid_and_overdue` (comp_ratio < 1 **and** no raise for 12+ months) and `log_annual_fixed_pay`.

## 7. Why fit on training data only

1. The test set stands in for future employees, so nothing about it (not even its median or average) may be known while the pipeline learns.
2. If medians, scales or category lists are learned from all rows, test information leaks into training and the score looks better than the model really is.
3. In production the fitted pipeline is frozen and reused on new people. Fitting on training rows only rehearses exactly that.

The tests check this: the scaler's learned mean equals the **training** mean, and transforming test rows never changes the learned medians. Fitting with shuffled labels gives identical features, so `y` is never used.

## 8. Honest limits and what comes next

* History columns do **not** lift the overall CV score yet: 0.711 with or without them. 84% of training rows have no history and get the median. CX-03 compares both settings and a snapshot-only view.
* The monthly sheets contain injected attendance and payroll anomalies (to be caught in CX-05/06). The summaries use sums, maxima and a 0–1 cap on bonus share, but a few anomalous months still flow into them.
* **CX-03:** `Pipeline([("features", build_pipeline()), ("model", LogisticRegression(class_weight="balanced"))])` with stratified 5-fold CV against `baseline_benchmarks`.

## 9. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What does `build_pipeline()` do? | Takes raw employee rows and returns numbers a model can use: remove forbidden columns, fix bad values, add attendance/payroll history, add HR features, then fill blanks, scale numbers and one-hot the text. |
| Why a Pipeline instead of a few pandas lines? | One object, fitted once, used the same way on training rows, test rows and new people. It also refits correctly inside each cross-validation fold, so nothing is copy-pasted. |
| What is a ColumnTransformer? | It sends different columns to different treatments (numbers → impute + scale, text → impute + one-hot) and glues the results back together. Unlisted columns are dropped. |
| How do you know no leak gets in? | The first step removes the target and 6 leakage columns. Only allow-listed columns pass. Tests show the output is identical when the target is flipped or removed, and when future months are poisoned. |
| Why only months before the observation date? | Anything after it would not be known when we score a real employee. And leavers vanish from later months: "months on record" alone scored ROC-AUC 0.96. |
| What happens to the 2,000 rows without history? | Their six history columns get the **training** median. I did not add a "missing history" flag, because it would just mark the data source. |
| Why `raise_overdue_band`? | HR thinks in annual raise cycles. 18+ months without a raise: 32% left vs 11% on cycle (training split). |
| Fit on training only: why? | Test rows stand in for the future. Even their median must not shape the pipeline, or the score is flattering and fake. |
