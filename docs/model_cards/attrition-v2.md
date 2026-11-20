# Model Card: Attrition risk · `attrition-v2` (CX-20)

| | |
|---|---|
| **Status** | **In use.** It produces the 2026 risk report behind `GET /v1/attrition/risk` and `/v1/attrition/risk/{employee_id}` (HR and Admin only), the chat's risk answers, the console's *People at risk* tab and the monitor's drift checks |
| **Built in** | CX-13 (model), CX-14 (explanations), CX-17 (API), CX-18 (monitoring) |
| **Evidence** | [CX-13 report](../../reports/CX-13_attrition_v2_report.md) · [comparison table](../../reports/cx13_comparison.md) · [CX-14 report](../../reports/CX-14_explain_risk_report.md) · [2026 risk report](../../reports/cx14_attrition_risk_2026.csv) · [CX-18 report](../../reports/CX-18_monitoring_report.md) |

## Purpose
Rank the 430 active employees by their chance of leaving within 12 months and give 3 plain-English reasons for each score, so that HR can plan supportive conversations, starting with the High band.

## Not for
* **Any decision about a person:** not pay, promotion, performance rating, dismissal or hiring. Every row says it needs human review.
* **Anyone outside HR and Admin.** A manager or employee must never see a colleague's score.
* **Reading a score as a person's intention.** A score of 0.30 means that about 3 in 10 people *with a similar record* left. It does not mean that this person wants to leave.
* **Any data outside its training range:** another company, other columns, or a batch the monitor has not checked.

## Data
* **Training:** `attrition_dataset`, 2,383 rows after the CX-01 clean-up (6 hidden duplicates removed from 2,389), with **349 leavers (14.6%)**. Target: `left_within_12m`.
  * Observation dates run from January 2021 to 30 September 2025.
  * **2,000 rows are the kit's generated history** (2021-2025). They have no monthly survey or review records.
  * **383 rows are the real snapshot** of 30 September 2025.
* **Scored:** `attrition_scoring_2026`, the 430 active employees on 30 September 2026.
* **Removed:**
  * The 6 leakage columns: `exit_date`, `resignation_date`, `exit_reason`, `exit_interview_done`, `fnf_settlement_amount`, `voluntary_left_within_12m`. In CX-01 one of them alone scored a ROC-AUC of 0.96 to 1.00. A guard in the pipeline stops them from reaching any later step.
  * The id columns: `row_id`, `employee_id`, `observation_date`, `source`.
* **Protected attributes:** the data has no gender or age column. The kit's vault (`unlock_CX-15`) holds both for these employees. They are used only to measure (see Fairness), never as inputs.

## Method
* **Features:** the CX-02 pipeline turns raw rows into 139 model inputs. Survey and review history is joined only for months up to each row's observation date, so nothing comes from the future. The 25 numbers and 7 categories (department, role, location, work mode, contract, education, raise-overdue band) are one-hot encoded and scaled. The pipeline is fitted on training rows only.
* **Algorithm:** LightGBM with very small trees: 3 leaves, 300 trees, learning rate 0.02, at least 30 rows per leaf, 80% of rows and 50% of columns per tree.
* **Calibration:** sigmoid, with `CalibratedClassifierCV(cv=5)`. A score is therefore a probability, and the model is an average of 5 LightGBM models.
* **Validation:** the CX-03 folds (stratified 5-fold, shuffled, seed 42), checked row by row against `cx03_oof_predictions.csv`.
  * The settings were tuned by **nested cross-validation** over 48 settings, inside each training fold.
  * The gain over logistic regression was tested with the corrected paired t-test, on the same folds and on 25 fresh folds.

## Metrics
All scores are out-of-fold over the 2,383 rows. The High band is the top 10% (238 people).

| Model | ROC-AUC (5 folds) | PR-AUC | Precision, High band | Recall, High band | Brier |
|---|---|---|---|---|---|
| `baseline_benchmarks`: Dummy (always stays) | 0.500 | 0.146 | n/a | n/a | n/a |
| `baseline_benchmarks`: Logistic Regression (balanced) | 0.713 ± 0.010 | 0.332 | n/a | n/a | n/a |
| `baseline_benchmarks`: Random Forest (300 trees) | 0.715 ± 0.018 | 0.336 | n/a | n/a | n/a |
| `attrition-v1` (calibrated logistic regression) | 0.712 ± 0.022 | 0.337 | 0.387 | 0.264 (92 of 349) | 0.1137 |
| **`attrition-v2`, honest estimate (nested CV)** | **0.718 ± 0.021** | 0.342 | 0.395 | 0.269 (94 of 349) | 0.1133 |
| `attrition-v2` as saved (settings chosen on these folds: optimistic) | 0.725 ± 0.024 | 0.349 | 0.395 | 0.269 (94 of 349) | 0.1124 |

* **Gain over logistic regression:** +0.008 on the CX-03 folds (4 of 5 folds won, p = 0.74) and +0.007 on 25 fresh folds (p = 0.57). Neither is real enough to claim.
* **Real snapshot rows only (383):** about **0.68** for both v1 and v2, against 0.71 to 0.72 overall.
* **2026 batch:** High 43, Medium 88, Low 299. Scores run from 0.021 to 0.452, with an average of 0.115.
* **Re-run on 20 Nov 2026:** every CX-13 and CX-14 table came out the same ([`cx20_evaluation_rerun.md`](../../reports/cx20_evaluation_rerun.md)).

## Explanations
* **How:** SHAP `TreeExplainer` on each of the 5 calibrated LightGBM models, averaged. It is exact for trees (tested). The 139 inputs are summed into 21 drivers a person can understand. The 3 drivers that raise a score the most become its reasons, each with the person's value next to the typical one.
* **Top drivers by average |SHAP|:**
  * engagement survey score 0.322;
  * pay raises 0.179;
  * manager changes 0.152;
  * time in the company or position 0.152;
  * work-from-home days 0.134;
  * pay against the role midpoint 0.090.
* **How often each is a reason, across the 430 people's top 3:** engagement 242, time in position 152, work from home 141, bonus 134, manager changes 120, attendance and leave 99. Pay raises are a reason for nobody: in 2026 almost everyone had a raise within the year, so raises lower most scores.
* **Worked example:** EMP-0599 (Marketing) has the highest score of the 430, **0.452 (High)**. The reasons:
  1. "Engagement survey score was 1.8 out of 5 (typical 3.6)."
  2. "Last performance rating was 2 of 5 (typical 3): check that goals and support are clear."
  3. "Works onsite, so few work-from-home days: 2% of days in the last 3 months (typical 38%)."

  The live console shows the same row (CX-19 screenshot).

## Fairness
Measured in CX-20 with gender and age from the vault, used only to measure ([`notebooks/20_model_cards.ipynb`](../../notebooks/20_model_cards.ipynb), [results](../../reports/cx20_attrition_fairness.md)).

| 2026 batch (430 people) | Average score | Gap, raw | Gap, like for like (same department and job level) | p |
|---|---|---|---|---|
| Women (183) vs men (235) | 10.8% vs 12.0% | −1.1 points | **−1.8 points** | **0.02** |
| Aged 35-44 (125) vs 25-34 (265) | 9.7% vs 12.0% | −2.2 points | **−2.0 points** | **0.03** |
| Under 25 (36) vs 25-34 | 14.0% vs 12.0% | +2.0 points | +2.1 points | 0.22 |

* **Against the real leave rates** (training rows, out of fold):
  * Women left more often than men (15.5% against 13.9%), yet v2's average score for women is slightly lower (15.2% against 15.4%). It over-states men's risk by 1.5 points and under-states women's by 0.3.
  * People aged 35-44 are under-stated (14.8% scored, 15.4% real) and under-25s over-stated (16.2% against 14.6%).
  * Ranking quality is about the same in every group large enough to measure (ROC-AUC 0.72 to 0.74).
* **What it means:** in a retention tool, a lower score means less attention. Women and people aged 35-44 would be flagged less often than their real leave rates justify.
* **How sure:** with several groups compared, p ≈ 0.02 is a warning to investigate, not proof. The 45+ group (4 people in 2026) is too small to read.
* **The baseline does not show the gender gap:** attrition-v1 scores women and men alike, like for like (−0.1 points, p = 0.89). The gap comes with v2.
* **Proxies:** the inputs that track age most are overall experience (Spearman 0.73), job level (0.61) and tenure (0.36). Experience adds no accuracy (+0.0006 ROC-AUC, p = 0.71), and v2 hardly uses it. So v2's age pattern comes from other inputs, or from real differences between the groups. **attrition-v3, the CX-20 Final Challenge, removes the age stand-in and is measured with the same tables.**
* **Wording:** time in the company is worded as context, never blame. Attendance and leave can reflect health or family, so those reasons carry no numbers and come with a care note.
* **Not monitored continuously:** the monitor re-checks the screener and pay every 6 hours. This measurement is a one-off, in notebook 20.

## Limits & risks
* **Weak on real data:** 2,000 of the 2,383 training rows are generated history. On the 383 real rows ROC-AUC is about 0.68, with a 95% interval of about 0.60 to 0.76.
* **Unstable reasons:** the 5 models inside v2 agree on a person's top input for only 63 to 80% of people. A third reason is less certain than a first.
* **The choice of model changes the list:** v1 and v2 put 76% of people in the same band, and 25 of the 43 High people are High under both.
* **Drift (CX-18):**
  * `months_since_last_raise` is at PSI 3.84, **ALERT**. This is acknowledged until 31 Mar 2027: it comes from the history rows' raise dates, not a changed workforce.
  * Tenure, work from home and comp ratio are at WATCH (0.21, 0.11 and 0.10).
  * Missing performance ratings rose from 7.6% to 22.6%, mostly the 97 people who joined less than a year ago.
* **Drift signs to watch:** the engagement score distribution (the top driver), missing ratings, and the timing of the April raise cycle.
* **Not validated against real outcomes:** who in the 2026 batch really leaves is only known in September 2027.
* **Release decision (CX-20): I would not release this model for named employees yet.** It scores named people, it was trained mostly on generated history, it reaches only about 0.68 ROC-AUC on real rows, and it carries a drift alert. Its scores also leave women and people aged 35-44 lower than their real leave rates suggest (see Fairness). Until it has been checked against real leavers, use department totals only. In this training release it stays live because CX-14, CX-17 and CX-19 asked for it. It runs on fictional data, for HR and Admin only, with a human-review note on every row.

## Version & owner
* **Version:** `attrition-v2`, trained 2026-11-04 03:44:09 UTC on `attrition_dataset` (md5 `01a9f91e…`).
* **Libraries:** LightGBM 4.7.0, scikit-learn 1.9.1, pandas 3.0.6.
* **File:** `models/attrition_v2.joblib` (476 KB), with its entry in `models/models_info.json`. If the installed libraries differ, `load_attrition()` rebuilds the model from those settings.
* **Status:** corrected in the registry on 20 Nov 2026 from "challenger" to "in use", because the API has served this version since CX-14. The saved file itself is unchanged.
* **Owner:** Shamshad Ali · card written 20 Nov 2026.
