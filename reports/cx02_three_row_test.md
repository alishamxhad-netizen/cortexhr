# CX-02 three-row test

Pipeline fitted on 2,380 training rows (the three rows held out), output shape (3, 139).

## Checks

| check | result |
|---|---|
| 3 rows out | True |
| every column numeric | True |
| no blanks | True |
| all values finite | True |
| no target / leakage / id column in output | True |
| same output when the target is flipped | True |
| same output when target + leakage columns are removed | True |

## Output (first 20 of 139 columns, transposed)

| feature | EMP-0433 | EMP-0614 | HIST-0770 |
|---|---|---|---|
| job_level | 0.4499 | 0.4499 | 0.4499 |
| tenure_months | -0.4691 | -1.2731 | -0.396 |
| total_experience_years | 0.1528 | 0.4142 | 0.2617 |
| previous_employers_count | -1.0329 | -0.1754 | -1.0329 |
| commute_distance_km | 0.0261 | -0.4269 | -0.2867 |
| log_annual_fixed_pay | 1.2051 | 0.9851 | 0.6792 |
| comp_ratio | 1.8133 | 0.437 | -0.8215 |
| raises_received | -0.1875 | -1.4187 | -0.1875 |
| last_raise_pct | 0.479 | -1.8311 | -0.7723 |
| months_since_last_raise | -0.7496 | -0.9992 | 0.2485 |
| promotions_received | -0.6411 | -0.6411 | 1.3907 |
| months_since_last_promotion | -0.1752 | -1.1153 | -0.8162 |
| internal_transfers | -0.2865 | -0.2865 | -0.2865 |
| last_performance_rating | 0.8068 | -0.3382 | -0.3382 |
| last_engagement_score | 2.323 | 0.0667 | -1.4375 |
| manager_changes_12m | -0.5545 | -0.5545 | -0.5545 |
| training_hours_12m | -0.3571 | -0.5061 | -0.2425 |
| attendance_rate_3m | 1.581 | 1.913 | 0.6381 |
| late_arrivals_3m | 2.0423 | 0.2616 | 0.7704 |
| avg_overtime_hours_per_month_3m | -0.4069 | -0.4069 | -0.4069 |
