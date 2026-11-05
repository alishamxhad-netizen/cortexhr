# CX-14 · Drivers: kind, strength and how often they are a reason

| driver | label | kind | model inputs | average \|SHAP\| | reason 1 for | in the top 3 for | of the 43 High |
|---|---|---|---|---|---|---|---|
| engagement | Engagement survey score | act | 2 | 0.322 | 114 | 242 | 34 |
| raise | Pay raises | act | 7 | 0.179 | 0 | 0 | 0 |
| manager_changes | Manager changes | act | 1 | 0.152 | 83 | 120 | 32 |
| time_in_position | New to the company or position | context | 6 | 0.152 | 20 | 152 | 0 |
| work_from_home | Work-from-home days | act | 4 | 0.134 | 63 | 141 | 22 |
| pay | Pay against the role midpoint | act | 2 | 0.09 | 42 | 89 | 8 |
| performance | Last performance review | act | 2 | 0.076 | 39 | 51 | 15 |
| bonus | Bonus in the last 6 months | act | 2 | 0.072 | 24 | 134 | 10 |
| workload | Working hours and overtime | act | 2 | 0.053 | 4 | 13 | 1 |
| commute | Commute | context | 2 | 0.052 | 8 | 32 | 3 |
| attendance_leave | Attendance and leave | sensitive | 8 | 0.044 | 14 | 99 | 1 |
| education | Education | context | 28 | 0.018 | 5 | 27 | 3 |
| department | Department turnover | context | 11 | 0.016 | 1 | 13 | 0 |
| contract | Contract type | context | 2 | 0.016 | 6 | 14 | 0 |
| training | Training | act | 1 | 0.01 | 0 | 31 | 0 |
| experience | Overall experience | sensitive | 1 | 0.009 | 2 | 49 | 0 |
| previous_employers | Previous employers | context | 1 | 0.009 | 4 | 29 | 0 |
| job_level | Job level | context | 1 | 0.002 | 0 | 17 | 0 |
| role | Role | context | 46 | 0.002 | 0 | 2 | 0 |
| location | Work location | context | 9 | 0.002 | 1 | 22 | 0 |
| transfers | Internal transfers | context | 1 | 0 | 0 | 0 | 0 |

## Drift of the main inputs, training vs 2026 (PSI: < 0.10 stable, 0.10-0.25 watch, > 0.25 drift)

| input | training median | 2026 median | PSI | reading |
|---|---|---|---|---|
| last_engagement_score | 3.5 | 3.6 | 0.06 | stable |
| manager_changes_12m | 0 | 0 | 0 | stable |
| tenure_months | 31 | 34 | 0.21 | watch |
| months_since_last_raise | 9 | 5 | 3.85 | drift |
| wfh_share_3m | 0.39 | 0.38 | 0.11 | watch |
| comp_ratio | 1.03 | 0.99 | 0.1 | stable |
| hist_bonus_share_6m | 0.04 | 0.04 | 0.02 | stable |
| commute_distance_km | 9.7 | 9.5 | 0.02 | stable |
| training_hours_12m | 21.7 | 21.15 | 0.07 | stable |

## attrition-v1 vs attrition-v2 bands on the 430

| attrition-v1 band | High | Low | Medium |
|---|---|---|---|
| High | 25 | 6 | 12 |
| Low | 4 | 260 | 36 |
| Medium | 14 | 33 | 40 |
