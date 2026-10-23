# CX-01 · Data Audit & Leakage Hunt: Audit Report

| | |
|---|---|
| **Project** | CortexHR (Aura Workforce) · fictional client Zenith Nova Technologies |
| **Task** | CX-01, Week 1 Day 1 · Module M1 Data Foundations & Baselines |
| **Data** | `03_Data/csv/attrition_dataset.csv`: 2,389 rows × 42 columns (fictional training data) |
| **Code** | `notebooks/01_data_audit.ipynb`, `cortexhr/audit.py`, `cortexhr/cleaning.py`, `tests/` |
| **Environment** | Python 3.13 · pandas 3.0 · scikit-learn 1.9 (also works with pandas 2.2+) |

## 1. Summary

* **21 distinct problems** found (the task asks for at least 8). The full table is in [`cx01_audit_table.md`](cx01_audit_table.md) and is copied in section 4.
* **6 leakage columns, every one proven.** Five are exit paperwork, written only after a person leaves. The sixth, `voluntary_left_within_12m`, is a second label. A model that sees *one* of these columns alone scores ROC-AUC 0.96-1.00. The *whole* honest model scores about 0.71.
* **Class imbalance:** 349 of 2,389 employees (14.6%) left. A "model" that always says *stays* is 85.4% accurate and catches **0** leavers.
* **6 hidden duplicate rows.** `df.duplicated()` reports 0 because the copies got new `row_id` values.
* **Answer key (checked only after the table was finished):** **98 of 98** planted problems found, 0 missed, 0 false flags.

**One row** = one employee measured on one `observation_date`. **Target** `left_within_12m` = 1 if the employee's exit falls within the 12 months after that date.

## 2. Class balance

![Class balance](figures/cx01_class_balance.png)

| Model | Accuracy | Recall (leavers caught) | ROC-AUC |
|---|---|---|---|
| "Always stays" dummy (my 5-fold CV) | 0.854 | 0.000 | 0.500 |
| `baseline_benchmarks`, Dummy row | 0.854 | 0.000 | 0.500 |

**In plain words:** if 85 of every 100 people stay, a parrot that always says *stays* is right 85 times. It still never warns HR about the 15 who leave, and those 15 are the whole point. Accuracy only rewards the majority. From CX-03 on I use stratified folds, `class_weight="balanced"`, and judge models by ROC-AUC, PR-AUC, precision and recall.

## 3. Leakage hunt

A column leaks if it is only known **after** the outcome. When we score the 430 active employees in 2026, it will be blank for all of them.

```
features measured ──●──────── 12-month window ────────●──► exit_date, resignation_date, exit_reason,
            observation_date                                exit interview, F&F settlement
```

**Proof:** I compared how often each column is filled for leavers vs stayers. Then I measured the honest 5-fold cross-validated ROC-AUC of a model that sees **only that column**, on de-duplicated rows.

| Column | Filled for leavers | Filled for stayers | One-column CV ROC-AUC | Verdict |
|---|---|---|---|---|
| `exit_date` | 100% | 0% | **1.00** | Leak: drop |
| `exit_reason` | 100% | 0% | **1.00** | Leak: drop |
| `exit_interview_done` | 100% | 0% | **1.00** | Leak: drop |
| `fnf_settlement_amount` | 100% | 0% | **1.00** | Leak: drop |
| `resignation_date` | 92% | 0% | **0.96** | Leak: drop |
| `voluntary_left_within_12m` | 92% (=1) | 0% | **0.96** | Second label: drop from inputs |

![Leakage proof](figures/cx01_leakage_proof.png)

**Same model, with and without one exit column (5-fold CV):**

| Logistic regression (balanced) | ROC-AUC | Benchmark |
|---|---|---|
| Clean columns only | 0.705 ± 0.016 | 0.713 |
| + `fnf_settlement_amount` | **1.000** | 1.000 (LEAKY row) |

**Safe-looking columns I checked and kept:**
* `dept_attrition_rate_prior_12m` scores only 0.50 alone. Its value differs from each department's actual leave rate in this table (e.g. D04: prior 0.18 vs actual 0.14), so it is built from the 12 months *before* the snapshot.
* `comp_ratio` (0.51), `months_since_last_raise` (0.59), `last_engagement_score` (0.59) and the 3-month attendance windows (≈0.5) all show realistic, modest signal for genuine drivers.
* **IDs and metadata** (`row_id`, `employee_id`, `observation_date`, `source`) carry no honest signal (CV ≈ 0.48-0.55). An in-sample look-up of `employee_id` "predicts" perfectly (AUC 1.00). That is memorisation, so IDs are never inputs.

**Label timing:** 0 rows break the rule "exit within 12 months after observation". **42 leavers had already resigned on or before the observation date** (9 snapshot, 33 extension). Their exit was known at snapshot time.

## 4. Audit table

| # | Problem | Type | Where | Rows | Evidence | What I will do |
|---|---|---|---|---|---|---|
| 1 | Exit paperwork leaks the label | Leakage | exit_date, exit_reason, exit_interview_done, fnf_settlement_amount | 349 | Filled for 100% of leavers and 0% of stayers; one-column CV ROC-AUC 1.00 each | Drop from every model input |
| 2 | resignation_date leaks voluntary exits | Leakage | resignation_date | 321 | Filled for 92% of leavers, 0% of stayers; CV ROC-AUC 0.96 | Drop from every model input |
| 3 | A second label sits among the features | Leakage | voluntary_left_within_12m | 321 | Equals 1 only for leavers (precision 100%); CV ROC-AUC 0.96 | Drop from inputs; use only as an alternative target |
| 4 | Exact duplicate rows | Duplicates | whole row except row_id (row_id 2384-2389) | 6 | df.duplicated() reports 0 because row_id differs; identical on the other 41 columns | Drop the later copy before any train/test split |
| 5 | Class imbalance | Target | left_within_12m | 349 | 14.6% left; 'always stays' dummy = 85.4% accuracy, 0% recall | Stratified 5-fold CV, class_weight='balanced', judge by ROC-AUC / PR-AUC / recall |
| 6 | Negative tenure | Impossible value | tenure_months | 4 | Values -1 to -5 months, while months_since_last_raise > tenure for the same rows | Set to missing, impute in pipeline |
| 7 | Negative total experience | Impossible value | total_experience_years | 10 | Values -1.1 to -0.1 years (all historical_extension) | Raise to tenure in years (logical floor) |
| 8 | Experience shorter than tenure | Logical inconsistency | total_experience_years vs tenure_months | 150 | Total experience includes tenure, so it cannot be smaller (count includes the negatives above) | Raise to tenure in years |
| 9 | Attendance rate above 100% | Impossible value | attendance_rate_3m | 2 | Max = 1.12 | Clip to 1.0 |
| 10 | WFH share outside 0-1 | Impossible value | wfh_share_3m | 213 | 190 below 0 (Onsite staff), 23 above 1 (Remote staff), all historical_extension | Clip to [0, 1] |
| 11 | Salary typo outliers | Outlier (typo) | annual_fixed_pay | 3 | EMP-0034, EMP-0433, EMP-0601: pay about 10x peers while comp_ratio is normal | Divide by 10 (comp_ratio confirms the scale) |
| 12 | Same city, different spellings | Inconsistent category | work_location | 13 | 16 values for 9 cities (BENGALURU, bengaluru, Bangalore, chennai, Madras, delhi ncr, Delhi-NCR) | Map to one canonical name per city |
| 13 | Missing commute distance and education | Missing value | commute_distance_km, highest_education | 70 | commute 55, education 15 | Commute: median-impute in pipeline + flag; education: 'Unknown' |
| 14 | Engagement survey non-response | Missing value | last_engagement_score | 528 | 22.1% blank; left rate 16.7% if blank vs 14.0% if answered | Impute in pipeline + 'responded' flag (non-response may itself be a signal) |
| 15 | Blanks that are by design | Structural missing | months_since_last_promotion, last_raise_pct, last_performance_rating | 1476 | 1459 never promoted, 202 never raised, 182 new joiners; 0 rows break these rules | Fill with meaning (months since joining, 0%) + flags; never a plain average |
| 16 | Already resigned at the snapshot | Label timing | resignation_date <= observation_date | 42 | Exit already known when features were measured (notice period) | Keep for now; sensitivity test without them in CX-03; exclude from risk lists |
| 17 | Two populations mixed in one table | Data provenance | source | 2389 | 383 unique snapshot rows (50 left, 13.05%) + 2,000 extension rows (299 left, 14.95%); range errors mostly in the extension | Never use source as a feature; report metrics for the real snapshot separately |
| 18 | ID and bookkeeping columns | Not a feature | row_id, employee_id, observation_date, source | 2389 | employee_id memorised in-sample (AUC 1.00) but honest CV AUC 0.50 | Exclude from model inputs; use only for joins and splits |
| 19 | Extreme but believable leave | Outlier (keep) | attendance_rate_3m, avg_hours_worked_3m, paid_leave_days_6m | 1 | EMP-0313: 20% attendance, 1.8 h/day, 51 paid leave days (consistent across columns) | Keep and flag for HR review; do not delete real extremes |
| 20 | Rare categories | Cardinality | role_id, job_level | 16 | 3 roles have under 10 rows (R048, R037, R009); job_level 6 has 2 rows | One-hot with handle_unknown='ignore' (and min_frequency) in CX-02 |
| 21 | Dates stored as text | Data type | observation_date, exit_date, resignation_date | 2389 | dtype is text, so date arithmetic fails | Parse with pd.to_datetime when needed |

Screenshot evidence: [`figures/cx01_audit_table.png`](figures/cx01_audit_table.png) · missing-value chart: [`figures/cx01_missing_values.png`](figures/cx01_missing_values.png)

## 5. Level-up: one reusable cleaning function

`cortexhr/cleaning.py → clean_attrition(df)` applies every decision above and returns the clean table plus a change log. `validate_clean()` then reports **0 violations** on all 11 checks. Result: 2,389 × 42 → **2,383 × 39** (6 duplicates and 6 leakage columns removed; 3 flags added: `never_promoted`, `has_performance_rating`, `engagement_responded`). 34 columns are allowed as model inputs (`audit.model_input_columns`).

Two design rules keep it leakage-safe:
1. It uses **fixed rules only** (clip, map, divide by 10), never averages. So it can run on train, test and the 2026 scoring rows alike.
2. **Median imputation waits for the CX-02 pipeline**, which is fitted on training folds only. Imputing with the whole table's median would let test rows influence training.

## 6. Comparison with the answer key (done after the table)

| Planted issue | Planted | I found | Missed | False flags |
|---|---|---|---|---|
| MISSING_VALUE | 70 | 70 | 0 | 0 |
| INCONSISTENT_CATEGORY | 13 | 13 | 0 | 0 |
| DUPLICATE_ROW | 6 | 6 | 0 | 0 |
| NEGATIVE_TENURE | 4 | 4 | 0 | 0 |
| SALARY_TYPO_OUTLIER | 3 | 3 | 0 | 0 |
| IMPOSSIBLE_VALUE | 2 | 2 | 0 | 0 |
| **Total** | **98** | **98** | **0** | **0** |

* **Beyond the key:** the key lists 5 leakage columns. I also drop `voluntary_left_within_12m` (a second label, AUC 0.96 alone). I also found 3 problems that were not planted: experience shorter than tenure (150 rows), WFH share outside 0-1 (213) and already-resigned employees (42).
* **Label nuance:** the key's window "2025-10-01 to 2026-09-30" applies to the 389 snapshot rows. The 2,000 extension rows use the 12 months after their own observation date (verified: 0 mismatches).

**Which problems nearly slipped through, and why?**
1. **Duplicates.** `df.duplicated()` returns 0. The copies only show when you compare rows *without* `row_id`.
2. **Old city names.** An automatic case/hyphen check finds 9 of the 13 spelling problems. `Bangalore` and `Madras` (4 rows) need local knowledge.
3. **Salary typos.** A ₹1.87 crore salary could belong to a real leader. Only the cross-check with `comp_ratio` proves it is an extra digit.

## 7. What this means for the next tasks

* **CX-02:** build the pipeline on `clean_attrition(df)` and `audit.model_input_columns()`. Impute, encode and scale *inside* the pipeline.
* **CX-03:** expect about 0.71 ROC-AUC for logistic regression. Anything above 0.9 means a leak came back. Also run the "without already-resigned" sensitivity check.
* **CX-14:** never put already-resigned people on a risk list. A risk score is a support signal for HR, not a decision.
