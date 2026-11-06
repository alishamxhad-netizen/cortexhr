# CX-15 · Metrics table: pay models vs the 'average by role' baseline

5-fold cross-validation (KFold, shuffle, seed 42) on 2,934 offers in 2026 rupees. 'vs baseline' = MAE saved per hire, paired by fold, with the corrected t-test (Nadeau & Bengio).

| model | MAE (Rs) | MAE sd over folds | MAE as % of band mid | R2 | R2 inside a role | vs baseline: Rs saved (folds won, p) |
|---|---|---|---|---|---|---|
| average by role, raw rupees (no market index) | 183,025 | 5,909 | 17.98 | 0.8909 | -5.009 | -115,900 (0/5, p = 0.00) |
| average by role (baseline) | 67,127 | 2,572 | 6.5 | 0.9803 | -0.017 |  |
| band midpoint (the company's own answer) | 66,628 | 1,781 | 6.46 | 0.9807 | -0.01 | +499 (2/5, p = 0.56) |
| linear: band midpoint + level + experience | 65,192 | 1,955 | 6.33 | 0.9816 | 0.031 | +1,936 (5/5, p = 0.06) |
| gradient boosting (LightGBM), defaults | 68,253 | 2,906 | 6.59 | 0.9796 | -0.048 | -1,126 (1/5, p = 0.19) |
| gradient boosting (LightGBM), small trees | 66,534 | 2,097 | 6.44 | 0.9807 | 0.002 | +593 (4/5, p = 0.28) |
| linear + career gap (copies history: comparison only) | 64,846 | 2,110 | 6.3 | 0.9818 | 0.042 | +2,282 (5/5, p = 0.06) |
| SHIPPED: linear, career-gap penalty removed | 65,123 | 1,835 | 6.33 | 0.9817 | 0.032 | +2,005 (5/5, p = 0.06) |

Trained on hires up to 2022, tested on 2023-2026: average by role (baseline) MAE Rs 70,887, SHIPPED MAE Rs 67,242

## Features: used and left out

| column | decision | why |
|---|---|---|
| role_id -> band_mid_2026 | use | the role sets the pay band: by far the biggest factor |
| job_level | use | seniority within the band |
| prior_experience_years | use | experience the person brings to the job |
| career_gap_months | left out | a past pay penalty on career breaks (the data dictionary calls it a planted bias), not a job requirement |
| skills_count | left out | a noise variable (data dictionary) |
| hire_year / hire_date | left out | when the offer was made, already handled by the market index |
| market_index | converts the target | used once, to turn every offer into 2026 rupees |
| source | left out | where the row came from, not about the job |
| work_location | left out | adds nothing (cross-validated MAE 65,307 vs 65,192 without it) and can stand in for where people come from |
| highest_education | left out | adds nothing (MAE 65,312) and can stand in for background; the role already sets the requirement |
| gender | left out | not in the data; only in the vault, to measure gaps |
