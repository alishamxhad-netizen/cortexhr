# Model Card: Attendance anomaly detector · `iforest-attendance-1.0` (CX-20)

| | |
|---|---|
| **Status** | **In use.** It serves `POST /v1/anomaly/attendance` and `/v1/anomaly/attendance/batch` (up to 1,000 rows) and the console's *Payroll checks* tab (attendance examples) |
| **Built in** | CX-05 (detector), CX-07 (reason sentences), CX-08 (saved bundle and API) |
| **Evidence** | [CX-05 report](../../reports/CX-05_attendance_anomaly_report.md) · [metrics](../../reports/cx05_metrics.md) · [flags frozen before the labels](../../reports/cx05_flags_before_labels.csv) · [CX-07 report](../../reports/CX-07_reason_codes_report.md) · [CX-08 report](../../reports/CX-08_anomaly_api_report.md) |

## Purpose
Flag unusual employee-months of attendance, with a reason code and one plain sentence, so that an HR or payroll clerk checks them before pay is calculated. The flags are ranked so that the clerk can stop after about 10 a month.

## Not for
* **Disciplinary action** or judging a person's commitment or health.
* **Proof of fraud.** A flag means "please check this record", never "this person did something wrong".
* **Leave decisions.** Approved leave is treated as explained on purpose.

## Data
* **Training:** `attendance_monthly_features`, **7,339 employee-months** for 528 employees, April 2025 to September 2026 (csv md5 `b1835af8…`).
* **Labels:** `unlock_CX-05` holds 150 injected anomalies of 5 types. The vault was opened **only after** the 248 flags had been frozen in `cx05_flags_before_labels.csv`, and the labels were used only to measure. A test shows that adding a label column changes nothing.
* **Removed:** nothing about the person beyond the attendance figures. No name, department or protected attribute is an input.

## Method
* **Features, made fair:**
  * shares of scheduled days: present, *covered* (approved paid leave counts as explained) and unpaid;
  * hours per present day, which fixes a quirk: leave days used to count as 0-hour days;
  * late days per present day, the longest unpaid streak, unpaid half days, overtime;
  * change against the person's own median month (covered days, hours, lateness).
* **Model:** `IsolationForest(n_estimators=300, contamination=0.03, random_state=42)`, fitted without labels. The 3% is a review budget chosen in advance.
* **Rules:** HR rules for what is wrong by definition. Their reason codes are `NO_ATTENDANCE`, `IMPOSSIBLE_HOURS`, `LONG_UNPAID_ABSENCE` and `FREQUENT_LATE`. A model-only flag gets `PATTERN_SHIFT`, with the sentence naming the feature furthest from the person's usual month.
* **Final flag:** a rule fires **or** the model scores the month in its top 3%. Flags are ranked rule hits first, then by model score.
* **Saved:** the forest, the feature list, the thresholds, each employee's usual values and the company's, the sorted training scores (so that one row's percentile equals its batch rank) and the version. The API loads it once at start-up.

## Metrics
Measured against the 150 injected anomalies.

| Detector | Flagged | Caught | Precision | Recall |
|---|---|---|---|---|
| `anomaly_baselines` benchmark (IsolationForest 3%, raw columns) | 221 | n/a | 0.403 | 0.593 |
| My reproduction of the benchmark | 221 | 88 | 0.398 | 0.587 |
| IsolationForest 3% on my features | 221 | 123 | 0.557 | 0.820 |
| Rules only | 129 | 121 | 0.938 | 0.807 |
| **Rules or model (`iforest-attendance-1.0`)** | **248** | **150** | **0.605** | **1.000** |
| The same, reviewing 10 a month in priority order | 172 | 135 | 0.785 | 0.900 |

* **Recall by type:** 100% for all 5 types.
  * The forest alone finds 80% of IMPOSSIBLE_HOURS and 33% of LATE_SPIKE.
  * The rules alone find 3% of SUDDEN_DROP.
  * That is why the detector uses both.
* **Re-run on 20 Nov 2026:** the same tables (`cx20_evaluation_rerun.md`).

## Explanations
* **Every flag has a reason:** a reason code plus one sentence a clerk can read without help (CX-07). All 248 attendance sentences pass the readability checks: plain words, no column names, at most 32 words (the longest of all 451 flags is 24). In the CX-07 friend test, a Statistics student understood all 20 sample flags without help; the sample covered every reason code that fired, attendance and payroll.
* **Worked example** (the API's example request `attendance_impossible_hours.json`, EMP-0374, January 2026): `IMPOSSIBLE_HOURS`, anomaly score 1.0. "An average of 18.9 hours a day for every day present in January 2026 is not humanly possible."

## Fairness
* **Leave is not an anomaly:** 35 months are fully covered by approved paid leave (maternity and similar). The benchmark's recipe (raw columns) flags all 35; this detector flags none.
* **No protected attribute** is an input, and none exists in this data to measure group gaps with.
* **Comparing a person with their own months** treats different working patterns fairly. But a new joiner has a short history, so their "usual" values rest on few months.

## Limits & risks
* **Shaped by the type list:** the kit's answer-key notes named the 5 injected types before the rules were written. For a kind of anomaly nobody listed, recall would be lower. The benchmark reproduction is the fully label-blind reference.
* **"Own history" uses every month of the record**, which suits a batch audit. A live monthly check should compare only with *earlier* months.
* **Clean test data:** injected anomalies are cleaner than real ones, so real-world precision will be lower.
* **Drift signs to watch:** the share of rows flagged each month (expect about 3% from the model), rule hits rising after a policy change (for example a new shift pattern), and leave-type codes the features do not know.

## Version & owner
* **Version:** `iforest-attendance-1.0`, trained 2026-10-28 03:24:04 UTC (contamination 0.03, seed 42).
* **Libraries:** scikit-learn 1.9.1, pandas 3.0.6, numpy 2.5.4, Python 3.13.16.
* **File:** `models/anomaly_attendance_v1.joblib` (591 KB); reason codes in `models/reason_codes_v1.json`; entry `attendance` in `models/models_info.json`.
* **Owner:** Shamshad Ali · card written 20 Nov 2026.
