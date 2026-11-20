# CX-20 · Attrition models: drivers, and scores by gender and age

Computed by `notebooks/20_model_cards.ipynb` for the model cards. Gender and age come from the vault (`unlock_CX-15_protected_attributes.csv`) and are used only to measure.

## What each model leans on (2026 batch, log-odds)

| driver | attrition-v2 (average \|SHAP\|) | attrition-v1 (average \|contribution\|) |
|---|---|---|
| engagement | 0.322 | 0.506 |
| raise | 0.179 | 0.889 |
| time_in_position | 0.152 | 0.496 |
| manager_changes | 0.152 | 0.349 |
| work_from_home | 0.134 | 0.28 |
| pay | 0.09 | 0.447 |
| performance | 0.076 | 0.179 |
| bonus | 0.072 | 0.222 |
| workload | 0.053 | 0.31 |
| commute | 0.052 | 0.177 |
| attendance_leave | 0.044 | 0.292 |
| education | 0.018 | 0.245 |
| contract | 0.016 | 0.332 |
| department | 0.016 | 0.391 |
| training | 0.01 | 0.024 |
| experience | 0.009 | 0.492 |
| previous_employers | 0.009 | 0.073 |
| location | 0.002 | 0.186 |
| job_level | 0.002 | 0.362 |
| role | 0.002 | 0.309 |
| transfers | 0 | 0.02 |

## The 2026 batch (430 people): average score by group

Gaps in percentage points of risk against men and against the 25-34 band; like for like = same department and job level; p from 1,000 shuffles inside those strata. High band = top 10%.

| model | by | group | people | average_score_pct | raw_gap_pts | like_for_like_pts | p_value | high_band_pct |
|---|---|---|---|---|---|---|---|---|
| attrition-v1 | gender | Female | 183 | 14.18 | 0.31 | -0.13 | 0.894 | 11.5 |
| attrition-v1 | gender | Male | 235 | 13.88 |  |  |  | 8.9 |
| attrition-v1 | gender | Other | 12 | 12.68 | -1.2 | -1.78 | 0.596 | 8.3 |
| attrition-v1 | age_band | 25-34 | 265 | 14.62 |  |  |  | 11.3 |
| attrition-v1 | age_band | 35-44 | 125 | 12.1 | -2.52 | -2.05 | 0.09 | 6.4 |
| attrition-v1 | age_band | 45+ | 4 | 10.98 | -3.65 | 2.73 | 0.697 | 0 |
| attrition-v1 | age_band | <25 | 36 | 16.01 | 1.38 | 1.88 | 0.367 | 13.9 |
| attrition-v2 | gender | Female | 183 | 10.82 | -1.14 | -1.77 | 0.021 | 9.3 |
| attrition-v2 | gender | Male | 235 | 11.96 |  |  |  | 10.6 |
| attrition-v2 | gender | Other | 12 | 11.34 | -0.63 | -1.49 | 0.542 | 8.3 |
| attrition-v2 | age_band | 25-34 | 265 | 11.95 |  |  |  | 11.3 |
| attrition-v2 | age_band | 35-44 | 125 | 9.73 | -2.21 | -1.99 | 0.026 | 7.2 |
| attrition-v2 | age_band | 45+ | 4 | 10.57 | -1.38 | 0.82 | 0.853 | 0 |
| attrition-v2 | age_band | <25 | 36 | 13.97 | 2.03 | 2.05 | 0.22 | 11.1 |

## Out-of-fold on the 2,383 training rows: right on average, and as good, for every group?

CX-03 folds, each version's saved settings (v2's chosen on these folds, so optimistic).

| model | by | group | people | real_leave_rate_pct | average_score_pct | roc_auc |
|---|---|---|---|---|---|---|
| attrition-v1 | everyone | all | 2383 | 14.6 | 14.9 | 0.712 |
| attrition-v1 | gender | Female | 1011 | 15.5 | 14.7 | 0.717 |
| attrition-v1 | gender | Male | 1311 | 13.9 | 15 | 0.707 |
| attrition-v1 | gender | Other | 61 | 16.4 | 15.4 | 0.743 |
| attrition-v1 | age_band | 25-34 | 1471 | 14.4 | 14.8 | 0.713 |
| attrition-v1 | age_band | 35-44 | 631 | 15.4 | 15.1 | 0.711 |
| attrition-v1 | age_band | 45+ | 28 | 10.7 | 10.8 | 0.6 |
| attrition-v1 | age_band | <25 | 253 | 14.6 | 15.3 | 0.717 |
| attrition-v2 | everyone | all | 2383 | 14.6 | 15.3 | 0.724 |
| attrition-v2 | gender | Female | 1011 | 15.5 | 15.2 | 0.723 |
| attrition-v2 | gender | Male | 1311 | 13.9 | 15.4 | 0.726 |
| attrition-v2 | gender | Other | 61 | 16.4 | 14.8 | 0.743 |
| attrition-v2 | age_band | 25-34 | 1471 | 14.4 | 15.5 | 0.728 |
| attrition-v2 | age_band | 35-44 | 631 | 15.4 | 14.8 | 0.725 |
| attrition-v2 | age_band | 45+ | 28 | 10.7 | 9.4 | 0.573 |
| attrition-v2 | age_band | <25 | 253 | 14.6 | 16.2 | 0.724 |

## Which inputs track age (Spearman, 2,383 training rows)

| input | spearman_with_age |
|---|---|
| total_experience_years | 0.73 |
| job_level | 0.61 |
| tenure_months | 0.36 |
| raises_received | 0.34 |
| months_since_last_promotion | 0.24 |
| avg_overtime_hours_per_month_3m | -0.23 |
| previous_employers_count | 0.15 |
| promotions_received | 0.08 |
