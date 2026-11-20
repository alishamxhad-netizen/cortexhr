# Model Card: Attrition risk without the age stand-in · `attrition-v3` (CX-20 Final Challenge)

| | |
|---|---|
| **Status** | **Challenger: saved and documented, not served, and not recommended.** It costs no accuracy, but it does not reduce the gender or age gaps it was built to address (rule b, fixed before the run, fails) |
| **Built in** | CX-20 Final Challenge, on its own branch after release v1.0.0 |
| **Evidence** | [Final Challenge notes](../final_challenge.md) · [results](../../reports/cx20_challenge_attrition_v3.md) · [chart](../../reports/figures/cx20_challenge_v2_v3.png) · [`notebooks/21_final_challenge_attrition_v3.ipynb`](../../notebooks/21_final_challenge_attrition_v3.ipynb) |

## Purpose
To test one fairness fix for the attrition risk model: remove the input that tracks age most, and keep everything else equal. If it worked, v3 would replace `attrition-v2` behind the risk list.

## Not for
Everything in [`attrition-v2`'s *Not for*](attrition-v2.md#not-for): no decision about a person, nobody outside HR and Admin, and no reading a score as a person's intention. On top of that, it is **not served**: no endpoint uses it.

## Data
The same as `attrition-v2`:
* **Training:** `attrition_dataset`, 2,383 rows (349 leavers).
* **Scored:** the 430 people of `attrition_scoring_2026`.
* **Removed:** the 6 leakage columns and the id columns, **plus `total_experience_years`**, which tracks age (Spearman 0.73).
* **Protected attributes:** gender and age come from the vault (`unlock_CX-15`) and are used only to measure.

## Method
* **The same as `attrition-v2`, with one input fewer:** 138 model inputs instead of 139.
* **The same settings:** LightGBM with 3 leaves, 300 trees, learning rate 0.02, at least 30 rows per leaf, sigmoid calibration. They were **not re-tuned**, so any difference comes from the removed input.
* **How it leaves the input out:** `build_pipeline(exclude=V3_EXCLUDED)` drops the column from the features, so the model never sees it.
* **Validation:** the CX-03 folds plus 25 fresh folds, each with the corrected paired t-test against v2.

## Metrics
All scores are out-of-fold over the 2,383 rows, with identical settings for both versions.

| Model | ROC-AUC (5 folds) | PR-AUC | Leavers in the top 10% (of 349) | Brier |
|---|---|---|---|---|
| `baseline_benchmarks` Logistic Regression | 0.713 ± 0.010 | 0.332 | n/a | n/a |
| `attrition-v2` | 0.7246 ± 0.0267 | 0.349 | 94 | 0.1124 |
| **`attrition-v3`** | **0.7250 ± 0.0284** | **0.349** | **92** | **0.1124** |

* **Against v2:** +0.0004 on the CX-03 folds (p = 0.90) and −0.0001 on 25 fresh folds (p = 0.96). Accuracy holds (rule a).
* **The 2026 batch:** High 43, Medium 86, Low 301. 95.8% of people keep their v2 band, and 39 of the 43 High stay High.

## Explanations
* **How:** SHAP `TreeExplainer` on the 5 calibrated models, summed into the CX-14 drivers, exactly as for v2.
* **What changes:** no reason mentions career stage any more (it did for 49 people under v2). The first reason changed for 27 people.
* **Worked example:** EMP-0599 is still first, at **0.454 (High)**, with the same 3 reasons as under v2:
  1. engagement 1.8 out of 5;
  2. last performance rating 2 of 5;
  3. works onsite.

## Fairness
2026 batch; like for like means the same department and job level.

| Gap | `attrition-v2` | `attrition-v3` |
|---|---|---|
| Women vs men, like for like | −1.8 points (p = 0.02) | −1.7 points (p = 0.02) |
| Aged 35-44 vs 25-34, like for like | −2.0 points (p = 0.03) | **−2.2 points** (p = 0.02) |
| Under 25 vs 25-34, like for like | +2.1 points | +1.9 points |

* **Out of fold:** every group of 50+ people ends 0.0 to 0.2 points further from its real leave rate than under v2. So **rule (b) fails**, by tenths of a point.
* **Why removing experience did not help:** v2's age gap comes mainly from time in the company (longer tenure, lower scores), and experience had pushed slightly the other way. The gender gap comes mainly from engagement: women report higher engagement but left more often.

## Limits & risks
* **Every limit of `attrition-v2` applies:** mostly generated training history, about 0.68 ROC-AUC on real rows, and the raise-timing drift alert.
* **Not a fairness fix:** removing an age stand-in leaves the gaps, because they come from real signals whose link to leaving differs by group.
* **Drift signs to watch:** the same as v2. And if it were ever served, the group gaps should be in the monitor first.

## Version & owner
* **Version:** `attrition-v3`, trained 2026-11-19 19:04:31 UTC (20 Nov in India) on `attrition_dataset`, with v2's settings.
* **Libraries:** LightGBM 4.7.0, scikit-learn 1.9.1.
* **File:** `models/attrition_v3.joblib` (475 KB); entry `attrition_v3` in `models/models_info.json`, status "challenger".
* **Owner:** Shamshad Ali · card written 20 Nov 2026.
