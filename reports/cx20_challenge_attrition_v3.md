# CX-20 Final Challenge · attrition-v3 without the age stand-in

Computed by `notebooks/21_final_challenge_attrition_v3.ipynb`. v3 = v2 without `total_experience_years`, same settings, not re-tuned. Gender and age come from the vault and are used only to measure.

## Accuracy on the same folds (rule a)

| model | ROC-AUC (5 folds) | PR-AUC | precision, top 10% | leavers in the top 10% | Brier |
|---|---|---|---|---|---|
| attrition-v2 | 0.7246 ± 0.0267 | 0.3486 | 0.395 | 94 | 0.1124 |
| attrition-v3 | 0.7250 ± 0.0284 | 0.3491 | 0.387 | 92 | 0.1124 |

* v3 minus v2, CX-03 folds: {'folds': 5, 'mean_gain': 0.0004, 'sd': 0.0041, 'folds_won': 3, 't': 0.13, 'p_value': 0.901}
* v3 minus v2, 25 fresh folds: {'folds': 25, 'mean_gain': -0.0001, 'sd': 0.0028, 'folds_won': 11, 't': -0.06, 'p_value': 0.955}
* **Rule (a), accuracy holds: True**

## The 2026 batch: v2 → v3

| measure | value |
|---|---|
| same band | 95.8% |
| High in both | 39 of 43 |
| largest score change (points) | 2.4 |
| people with an experience reason under v2 | 49 |
| people with an experience reason under v3 | 0 |
| people whose first reason changed | 27 |

## Fairness: the 2026 batch (430 people)

| model | by | group | people | average_score_pct | raw_gap_pts | like_for_like_pts | p_value |
|---|---|---|---|---|---|---|---|
| attrition-v2 | gender | Female | 183 | 10.82 | -1.14 | -1.77 | 0.021 |
| attrition-v2 | gender | Male | 235 | 11.96 |  |  |  |
| attrition-v2 | gender | Other | 12 | 11.34 | -0.63 | -1.49 | 0.542 |
| attrition-v2 | age_band | 25-34 | 265 | 11.95 |  |  |  |
| attrition-v2 | age_band | 35-44 | 125 | 9.73 | -2.21 | -1.99 | 0.026 |
| attrition-v2 | age_band | 45+ | 4 | 10.57 | -1.38 | 0.82 | 0.853 |
| attrition-v2 | age_band | <25 | 36 | 13.97 | 2.03 | 2.05 | 0.22 |
| attrition-v3 | gender | Female | 183 | 10.96 | -1.02 | -1.67 | 0.024 |
| attrition-v3 | gender | Male | 235 | 11.98 |  |  |  |
| attrition-v3 | gender | Other | 12 | 11.6 | -0.38 | -1.08 | 0.656 |
| attrition-v3 | age_band | 25-34 | 265 | 12.1 |  |  |  |
| attrition-v3 | age_band | 35-44 | 125 | 9.67 | -2.43 | -2.17 | 0.019 |
| attrition-v3 | age_band | 45+ | 4 | 10.58 | -1.52 | 0.66 | 0.874 |
| attrition-v3 | age_band | <25 | 36 | 13.99 | 1.89 | 1.94 | 0.248 |

## Fairness: training rows out of fold (rule b)

| by | group | people | real_leave_rate_pct | v2_average_pct | v2_off_by_pts | v2_roc_auc | v3_average_pct | v3_off_by_pts | v3_roc_auc |
|---|---|---|---|---|---|---|---|---|---|
| gender | Female | 1011 | 15.5 | 15.2 | -0.3 | 0.723 | 15.2 | -0.3 | 0.723 |
| gender | Male | 1311 | 13.9 | 15.4 | 1.5 | 0.726 | 15.5 | 1.6 | 0.725 |
| gender | Other | 61 | 16.4 | 14.8 | -1.6 | 0.743 | 14.7 | -1.7 | 0.755 |
| age_band | 25-34 | 1471 | 14.4 | 15.5 | 1 | 0.728 | 15.5 | 1.1 | 0.728 |
| age_band | 35-44 | 631 | 15.4 | 14.8 | -0.5 | 0.725 | 14.7 | -0.6 | 0.727 |
| age_band | 45+ | 28 | 10.7 | 9.4 | -1.3 | 0.573 | 9 | -1.7 | 0.56 |
| age_band | <25 | 253 | 14.6 | 16.2 | 1.6 | 0.724 | 16.4 | 1.8 | 0.724 |

* **Rule (b), no group (50+ people) further from its real leave rate: False**


## Where v2's gaps come from (average SHAP per driver, log-odds; negative = lowers the first group's scores)

| driver (average SHAP, log-odds) | women minus men | 35-44 minus 25-34 |
|---|---|---|
| attendance_leave | -0.017 | 0.001 |
| bonus | 0 | -0.032 |
| commute | 0.009 | 0.022 |
| contract | -0.003 | -0.004 |
| department | 0.001 | -0 |
| education | 0.012 | -0.002 |
| engagement | -0.096 | -0.045 |
| experience | -0 | 0.022 |
| job_level | -0 | 0.002 |
| location | 0.001 | 0 |
| manager_changes | -0.014 | 0.002 |
| pay | 0.014 | -0.001 |
| performance | -0.005 | -0.011 |
| previous_employers | 0.003 | 0.002 |
| raise | -0.001 | -0.005 |
| role | 0 | -0.001 |
| time_in_position | -0.029 | -0.117 |
| training | 0.001 | 0.001 |
| transfers | 0 | 0 |
| work_from_home | 0.002 | -0.003 |
| workload | 0.001 | -0.016 |

## Decision

**Keep attrition-v2; attrition-v3 is not recommended** (rule a and rule b, fixed before the run). Not switched on live either way.

