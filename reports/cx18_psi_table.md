# CX-18 · PSI table: attrition_dataset (what the model learned from) vs attrition_scoring_2026 (who it scores now)

attrition_dataset: 2,389 rows the model learned from, observed Jan 2021 to Sep 2025 → attrition_scoring_2026: 430 people scored on 30 Sep 2026.
PSI = `cortexhr_helpers.psi` on the non-missing values; below 0.10 OK, 0.10 to 0.25 WATCH, above 0.25 ALERT. Missing shares are compared separately (more than 10 points: WATCH).

| input | share of the model (%) | PSI | verdict | missing then (%) | missing now (%) | missing verdict | mean then | mean now |
|---|---|---|---|---|---|---|---|---|
| Engagement survey score | 21.7 | 0.063 | OK | 22.1 | 17.0 | OK | 3.442 | 3.521 |
| Months since the last raise | 12.2 | 3.835 | ALERT (acknowledged) | 0.0 | 0.0 | OK | 10.99 | 5.012 |
| Manager changes in 12 months | 10.3 | 0.001 | OK | 0.0 | 0.0 | OK | 0.31 | 0.34 |
| Tenure in months | 9.1 | 0.209 | WATCH | 0.0 | 0.0 | OK | 37.776 | 42.977 |
| Work-from-home share (3 months) | 7.1 | 0.106 | WATCH | 0.0 | 0.0 | OK | 0.379 | 0.385 |
| Pay against the role midpoint | 6.1 | 0.104 | WATCH | 0.0 | 0.0 | OK | 1.033 | 1.008 |
| Last performance rating | 5.1 | 0.008 | OK | 7.6 | 22.6 | WATCH | 3.32 | 3.423 |
| Commute in km | 3.5 | 0.017 | OK | 2.3 | 0.0 | OK | 12.414 | 11.77 |
