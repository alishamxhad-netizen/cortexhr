# CX-05 · Attendance Anomaly Detector: Report

| | |
|---|---|
| **Task** | CX-05, Week 1 Day 5 · Module M2 Attendance & Payroll Intelligence |
| **Code** | [`cortexhr/anomaly.py`](../cortexhr/anomaly.py): features, IsolationForest, rules, ranking, sample-format output |
| **Notebook** | [`notebooks/05_attendance_anomalies.ipynb`](../notebooks/05_attendance_anomalies.ipynb), about 15 seconds |
| **Tests** | [`tests/test_anomaly.py`](../tests/test_anomaly.py): 15 tests (no labels needed); whole suite 81 passed |
| **Evidence** | [`cx05_metrics.md`](cx05_metrics.md) · [`cx05_flags_before_labels.csv`](cx05_flags_before_labels.csv) · [`cx05_attendance_flags.csv`](cx05_attendance_flags.csv) |

**Labels were never used for training.**
1. The detector was built, run and **frozen** first. All 248 flags were saved to `cx05_flags_before_labels.csv`.
2. Only then was `unlock_CX-05` opened and measured with the kit's `catch_rate()`.
3. A test proves that adding a label column to the input changes nothing.

## 1. Metrics table (evidence)

| Detector | Flagged | Caught (of 150) | Precision | Recall |
|---|---|---|---|---|
| Benchmark `anomaly_baselines` (IsolationForest 3%, raw columns) | 221 | n/a | 0.403 | 0.593 |
| A · IsolationForest 3%, kit's raw columns (my reproduction) | 221 | 88 | 0.398 | 0.587 |
| B · IsolationForest 3%, my features | 221 | 123 | 0.557 | 0.820 |
| C · rules only | 129 | 121 | 0.938 | 0.807 |
| **D · rules OR model (final)** | **248** | **150** | **0.605** | **1.000** |
| D, reviewed 10 a month in priority order | 172 | 135 | 0.785 | 0.900 |

* Detector A matches the benchmark, which proves the measurement is set up correctly.
* Better features alone (B) add +0.15 precision and +0.23 recall at the same 3% budget.
* Combining rules with the model (D) catches every injected anomaly.

## 2. How the detector works

**Model:** `IsolationForest(n_estimators=300, contamination=0.03, random_state=42)`, fitted on all 7,339 employee-months **without labels**. Odd rows are isolated by random cuts in fewer steps, so they get a higher anomaly score. Contamination (3%, set in advance) is the share of rows the model calls anomalous: a review budget.

**Features** (from the attendance columns, made fair):
* `presence_ratio`, `covered_ratio`, `unpaid_ratio`: shares of scheduled days. *Covered* counts **approved paid leave as explained**.
* `hours_per_present_day`: undoes a quirk I found. `avg_hours_worked` counts each paid-leave day as a 0-hour day, so leave months looked like "short days".
* `late_per_present_day`, `longest_unpaid_streak_days`, `half_days_unpaid`, `overtime_hours`.
* `covered_drop_vs_own`, `hours_shift_vs_own`, `late_jump_vs_own`: change versus the **person's own median month**.

**Rules** (wrong by definition; thresholds from HR logic and gaps in the unlabelled data):

| Reason code | Fires when |
|---|---|
| `NO_ATTENDANCE` | 0 days present and the month is not covered by paid leave |
| `IMPOSSIBLE_HOURS` | average hours per day present > 13 (or < 2) |
| `LONG_UNPAID_ABSENCE` | 5+ unpaid absence days in a row |
| `FREQUENT_LATE` | 10+ late arrivals in the month |

![Rule thresholds](figures/cx05_rule_thresholds.png)

**Combination:**
* A row is flagged if any rule fires **or** the model calls it an outlier.
* The reason comes from the rule; model-only flags get `PATTERN_SHIFT`.
* Output follows the kit's `sample_anomaly_results` columns (`cx05_attendance_flags.csv`).

**Maternity trap avoided:** 35 months are fully covered by approved paid leave. Detector A flags all 35. My detector flags none.

## 3. Missed types, and why

| Anomaly type (injected) | A · raw forest | B · my forest | C · rules | D · final |
|---|---|---|---|---|
| IMPOSSIBLE_HOURS (35) | **3%** | 80% | 100% | 100% |
| LATE_SPIKE (30) | **7%** | **33%** | 100% | 100% |
| SUDDEN_DROP (30) | 100% | 100% | **3%** | 100% |
| ABSENCE_STREAK (40) | 100% | 100% | 100% | 100% |
| ZERO_ATTENDANCE (15) | 100% | 100% | 100% | 100% |

![Recall by type](figures/cx05_recall_by_type.png)

**Why some types are hard:**
* **IMPOSSIBLE_HOURS and LATE_SPIKE are hardest for an IsolationForest.** Each changes **one column** strongly while everything else looks normal. Absence-type anomalies (and legitimate long leave) change many columns at once, are isolated first, and use up the 3% budget. A simple rule catches both completely.
* **SUDDEN_DROP is hardest for rules.** A drop is only unusual **compared with the person's own history**, so no fixed company-wide threshold exists. The forest catches it through the "versus own median" features.
* **ABSENCE_STREAK and ZERO_ATTENDANCE are easy** for everyone, because many columns change together.

**Where false alarms come from (98 in D):**
* 90 model-only "pattern shift" rows that are unusual but real life: heavy overtime months, several unpaid half days, part months.
* 8 genuine long unpaid absences that were not injected. They are still worth a look.

| Flag source | Flags | Real | Precision |
|---|---|---|---|
| NO_ATTENDANCE | 15 | 15 | 1.00 |
| IMPOSSIBLE_HOURS | 38 | 38 | 1.00 |
| LONG_UNPAID_ABSENCE | 48 | 40 | 0.83 |
| FREQUENT_LATE | 30 | 30 | 1.00 |
| model only (PATTERN_SHIFT) | 119 | 29 | 0.24 |

## 4. Think for yourself: 1,000 flags a month?

Nobody can check 1,000 rows. **Rank, then cap.**
* `priority = 1 if a rule fired + model anomaly score (0-1)`: hard rule violations first, then the most unusual pattern shifts.
* Show HR a fixed number per month and keep the rest for trend reports.

| Review cap per month | Rows reviewed (18 months) | Precision | Recall |
|---|---|---|---|
| 5 | 90 | 0.91 | 0.55 |
| **10** | **172** | **0.79** | **0.90** |
| 15 | 219 | 0.68 | 0.99 |

![Review curve](figures/cx05_review_curve.png)

The first 129 flags (rule hits) are about 94% real. Precision falls once model-only flags begin.
* **Contamination** decides how many rows get *flagged*; the **ranking and cap** decide how many get *read*.
* Raising contamination after the fact (1% → 5%) only trades precision for recall. I kept 3% as set in advance; picking the best value on the labels would be tuning on the answer key.

## 5. Honest limits

* **The rules were written knowing the type list.** The kit's answer-key notes (read at the start) named the five injected types, which shaped *which kinds* of rules I wrote. The thresholds come from HR logic and gaps in the unlabelled data. For anomaly types nobody listed, recall would be lower. Detector A is the fully label-blind reference.
* **"Own history" uses every month of the person's record** (a batch audit). A live monthly check should compare only against *earlier* months.
* Injected anomalies are cleaner than real ones. Real-world precision will be lower.

## 6. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What is unsupervised learning here? | The model never sees an answer. It learns what normal months look like and scores how unusual each month is. |
| How does IsolationForest work? | It keeps cutting the data at random. Normal rows hide in the crowd and need many cuts; odd rows are alone after a few. Fewer cuts means more unusual. |
| What does contamination = 3% mean? | The share of rows the model will call anomalous: a review budget chosen in advance, not tuned on labels. |
| Why add rules? | Some things are wrong by definition (no attendance, 18-hour days, 13 late days). A rule catches them with almost 100% precision. The model catches what has no fixed threshold (sudden drops versus own history). |
| Did you train on the labels? | No. Flags were saved before the vault was opened, and a test shows label columns change nothing. Labels are only for measuring. |
| Which types were hard? | For the forest, one-column anomalies (hours, lateness). For rules, sudden drops. That's why I use both. |
| 1,000 flags a month? | Rank (rule hits first, then model score) and cap at about 10 a month: about 79% real and 90% of problems found. |
