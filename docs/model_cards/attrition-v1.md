# Model Card: Attrition risk baseline · `attrition-v1` (CX-20)

| | |
|---|---|
| **Status** | **Baseline, not served.** It is kept as the model every new attrition version must beat. CX-13 kept it as the "champion" because v2's gain was within noise, but since CX-14 the API, the chat, the console and the monitor all use `attrition-v2` |
| **Built in** | CX-03 (logistic regression), CX-04 (calibration), CX-13 (saved with a version) |
| **Evidence** | [CX-04 report](../../reports/CX-04_evaluation_report.md) · [CX-04 manager note](../../reports/CX-04_manager_note.md) · [CX-13 comparison](../../reports/cx13_comparison.md) · [v1 vs v2 bands](../../reports/cx14_drivers.md) |

## Purpose
A simple, transparent yardstick for the 12-month attrition risk. A new version has to beat it on the same folds before it may replace the model in use.

## Not for
Any decision about a person, or any use by the API. It is the comparison point, not the model behind the live risk list. Everything in the *Not for* section of [`attrition-v2.md`](attrition-v2.md) applies here too.

## Data
The same as `attrition-v2`:
* **Training:** `attrition_dataset`, 2,383 rows after cleaning, with 349 leavers (14.6%). 2,000 rows are generated history; 383 are the real snapshot of 30 Sep 2025.
* **Removed:** the 6 leakage columns and the id columns.
* **Protected attributes:** none in the data. The vault (`unlock_CX-15`) holds gender and age, used only to measure.

## Method
* **Features:** the CX-02 pipeline (139 inputs; history joined only up to each row's observation date).
* **Algorithm:** a balanced logistic regression (`C = 1.0`, `class_weight="balanced"`).
* **Calibration:** sigmoid, with `CalibratedClassifierCV(cv=5)`. Without it, the balanced weights inflated every score: the baseline's average score was 0.392 against a 14.6% leave rate, and its Brier score 0.200.
* **Validation:** the CX-03 folds (stratified 5-fold, shuffled, seed 42).

## Metrics
All scores are out-of-fold over the 2,383 rows. The High band is the top 10% (238 people).

| Model | ROC-AUC (5 folds) | PR-AUC | Precision, High band | Recall, High band | Brier |
|---|---|---|---|---|---|
| `baseline_benchmarks`: Logistic Regression (balanced) | 0.713 ± 0.010 | 0.332 | n/a | n/a | n/a |
| CX-03 balanced logistic regression (uncalibrated) | 0.711 ± 0.021 | 0.334 | 0.361 | 0.246 | 0.200 |
| **`attrition-v1`** | **0.712 ± 0.022** | **0.337** | **0.387** | **0.264 (92 of 349)** | **0.1137** |
| `attrition-v2`, honest estimate | 0.718 ± 0.021 | 0.342 | 0.395 | 0.269 | 0.1133 |

* **Real snapshot rows only (383):** ROC-AUC 0.683 (the CX-03 logistic regression, which ranks people the same way).
* **Bands:** in the top band, 36 to 39% of people really left, against 14.6% overall. 25% of all leavers fall in that band (CX-04).
* **2026 batch:** an average score of 0.140 (v2: 0.115). v1 and v2 put 76% of the 430 people in the same band.

## Explanations
* **How:** for a logistic regression, each input's contribution is exact: its coefficient times the person's standardised value. Contributions are averaged over the 5 calibrated models and summed into the CX-14 drivers.
* **Main drivers on the 2026 batch** (average absolute contribution in log-odds, computed in [`notebooks/20_model_cards.ipynb`](../../notebooks/20_model_cards.ipynb) from the saved model):
  * pay raises 0.89;
  * engagement 0.51;
  * time in the company or position 0.50;
  * **overall experience 0.49**;
  * pay against the midpoint 0.45;
  * department 0.39.
* **Compared with v2:** v1 leans on raises and on overall experience far more than v2 does. In v2, experience is at 0.009 in SHAP terms.
* **Worked example:** the highest v1 score in 2026 is EMP-0639 at 0.638. Under v2 the highest is EMP-0599 at 0.452. The two models disagree about who comes first, which is one reason a list of named people needs care.

## Fairness
Measured in CX-20 with gender and age from the vault, used only to measure ([results](../../reports/cx20_attrition_fairness.md)).
* **Gender:** no gap like for like on the 2026 batch (women vs men −0.1 points, p = 0.89).
* **Age:** v1's scores fall with age. People aged 35-44 score 2.5 points below 25-34 (−2.1 like for like, p = 0.09), and under-25s score 1.4 points above.
* **The proxy:** v1 leans on overall experience almost as much as on engagement. Experience is the input that tracks age most (Spearman 0.73).
* **Against the real leave rates** (training rows, out of fold), v1 is closer than v2:

  | Group | Scored | Real |
  |---|---|---|
  | Women | 14.7% | 15.5% |
  | Men | 15.0% | 13.9% |
  | Aged 35-44 | 15.1% | 15.4% |
  | Under 25 | 15.3% | 14.6% |
* **Verdict:** the weight on an age stand-in and on raise timing (the input with the drift ALERT) are reasons to keep v1 as a yardstick only.

## Limits & risks
* **The same data limits as v2:** mostly generated history, and about 0.68 ROC-AUC on real rows.
* **A linear model:** it cannot capture interactions, such as manager changes mattering more for new joiners.
* **Raise timing:** it leans hardest on `months_since_last_raise`, whose training values come from the history rows' artificial raise dates (CX-18). It would react most to that drift.
* **Drift signs to watch:** the same as v2, above all raise timing and engagement.

## Version & owner
* **Version:** `attrition-v1`, trained 2026-11-04 03:44:08 UTC on `attrition_dataset` (md5 `01a9f91e…`).
* **Libraries:** scikit-learn 1.9.1, pandas 3.0.6.
* **File:** `models/attrition_v1.joblib` (252 KB), with its entry in `models/models_info.json`.
* **Status:** corrected in the registry on 20 Nov 2026 from "in use (champion)" to "baseline", because nothing has served it. The saved file is unchanged.
* **Owner:** Shamshad Ali · card written 20 Nov 2026.
