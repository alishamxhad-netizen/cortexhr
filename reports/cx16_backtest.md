# CX-16 · Backtest table

## The official test: the last 6 known months hidden (fitted up to March 2026)

| month | actual | baseline | kit sample method | model | model 80% range | inside the range | actual exits | baseline exits | model exits (80%) |
|---|---|---|---|---|---|---|---|---|---|
| Apr 2026 | 407 | 411.0 | 419.2 | 406.6 | 401-412 | yes | 6 | 4.0 | 6.8 (3-11) |
| May 2026 | 409 | 412.0 | 420.5 | 405.9 | 398-415 | yes | 4 | 6.0 | 7.3 (3-11) |
| Jun 2026 | 417 | 417.0 | 424.5 | 407.9 | 397-419 | yes | 4 | 5.0 | 6.7 (3-11) |
| Jul 2026 | 421 | 420.0 | 429.6 | 412.5 | 399-426 | yes | 6 | 4.0 | 5.6 (2-9) |
| Aug 2026 | 427 | 425.0 | 433.0 | 416.6 | 401-432 | yes | 2 | 5.3 | 4.7 (2-8) |
| Sep 2026 | 441 | 425.0 | 437.6 | 418.8 | 403-435 | NO | 3 | 3.7 | 4.6 (2-8) |

| metric | method | MAE | mean error (bias) | MAPE % | inside 80% range | forecasts |
|---|---|---|---|---|---|---|
| headcount_end | baseline | 4.33 | -2.00 | 1.01 |  | 6 |
| headcount_end | kit_sample_method | 8.21 | 7.08 | 1.97 |  | 6 |
| headcount_end | model | 8.93 | -8.93 | 2.08 | 0.83 | 6 |
| exits | baseline | 1.83 | 0.50 |  |  | 6 |
| exits | model | 1.92 | 1.79 |  | 1.00 | 6 |

The same model with all months weighted equally (before the change made after this test): headcount MAE 9.67.

## Every view

The design was chosen on the 25 earlier windows (forecasts ending by March 2026). MAE in people; bias = mean error (negative = forecast too low); 'inside 80% range' should be about 0.80.

| test | metric | method | forecasts | MAE | mean error (bias) | MAPE % | inside 80% range |
|---|---|---|---|---|---|---|---|
| official holdout (Apr-Sep 2026) | headcount_end | baseline | 6 | 4.33 | -2.00 | 1.01 |  |
| official holdout (Apr-Sep 2026) | headcount_end | kit_sample_method | 6 | 8.21 | 7.08 | 1.97 |  |
| official holdout (Apr-Sep 2026) | headcount_end | model | 6 | 8.93 | -8.93 | 2.08 | 0.83 |
| official holdout (Apr-Sep 2026) | exits | baseline | 6 | 1.83 | 0.50 |  |  |
| official holdout (Apr-Sep 2026) | exits | model | 6 | 1.92 | 1.79 |  | 1.00 |
| 25 earlier windows (design chosen here) | headcount_end | baseline | 150 | 9.65 | 6.77 | 2.56 |  |
| 25 earlier windows (design chosen here) | headcount_end | kit_sample_method | 150 | 19.75 | 13.49 | 5.19 |  |
| 25 earlier windows (design chosen here) | headcount_end | model | 150 | 5.45 | -1.22 | 1.48 | 0.90 |
| 25 earlier windows (design chosen here) | exits | baseline | 150 | 2.17 | -1.43 |  |  |
| 25 earlier windows (design chosen here) | exits | model | 150 | 1.60 | 0.07 |  | 0.85 |
| all 31 windows ending Mar 2024-Sep 2026 | headcount_end | baseline | 186 | 9.19 | 4.16 | 2.41 |  |
| all 31 windows ending Mar 2024-Sep 2026 | headcount_end | kit_sample_method | 186 | 18.88 | 13.79 | 4.91 |  |
| all 31 windows ending Mar 2024-Sep 2026 | headcount_end | model | 186 | 5.69 | -2.26 | 1.51 | 0.91 |
| all 31 windows ending Mar 2024-Sep 2026 | exits | baseline | 186 | 2.07 | -1.11 |  |  |
| all 31 windows ending Mar 2024-Sep 2026 | exits | model | 186 | 1.60 | 0.35 |  | 0.87 |

## By months ahead (all 31 windows, company headcount)

| horizon | baseline MAE | kit MAE | model MAE | model inside 80% | model range width |
|---|---|---|---|---|---|
| 1 | 4.71 | 14.64 | 2.88 | 0.94 | 12.03 |
| 2 | 6.77 | 16.63 | 4.32 | 0.90 | 18.01 |
| 3 | 8.06 | 18.29 | 5.68 | 0.94 | 22.65 |
| 4 | 10.45 | 19.94 | 6.61 | 0.87 | 26.69 |
| 5 | 11.90 | 21.40 | 7.13 | 0.94 | 29.77 |
| 6 | 13.26 | 22.37 | 7.54 | 0.90 | 32.62 |

## Departments (31 windows)

| department | headcount Sep 2026 | baseline MAE | kit MAE | model MAE | model inside 80% |
|---|---|---|---|---|---|
| D01 Engineering | 167 | 4.21 | 8.28 | 3.16 | 0.91 |
| D02 Product & Design | 26 | 1.41 | 2.34 | 1.32 | 0.93 |
| D03 Data & AI | 52 | 3.22 | 3.17 | 2.31 | 0.79 |
| D04 Sales | 46 | 3.66 | 4.49 | 2.55 | 0.83 |
| D05 Marketing | 13 | 1.09 | 1.38 | 1.00 | 0.98 |
| D06 Customer Support | 59 | 3.30 | 4.18 | 2.61 | 0.81 |
| D07 Human Resources | 20 | 1.62 | 2.44 | 1.12 | 0.98 |
| D08 Finance & Accounts | 17 | 1.67 | 2.64 | 1.34 | 0.93 |
| D09 Operations & IT | 29 | 2.26 | 2.35 | 1.77 | 0.87 |
| D10 Legal & Compliance | 11 | 0.88 | 0.77 | 0.61 | 0.98 |

## Events handled vs ignored (25 earlier windows)

| events | metric | method | MAE | mean error (bias) | MAPE % | inside 80% range | forecasts |
|---|---|---|---|---|---|---|---|
| handled | headcount_end | baseline | 9.65 | 6.77 | 2.56 |  | 150 |
| handled | headcount_end | kit_sample_method | 19.75 | 13.49 | 5.19 |  | 150 |
| handled | headcount_end | model | 5.45 | -1.22 | 1.48 | 0.90 | 150 |
| handled | exits | baseline | 2.17 | -1.43 |  |  | 150 |
| handled | exits | model | 1.60 | 0.07 |  | 0.85 | 150 |
| ignored | headcount_end | baseline | 9.65 | 6.77 | 2.56 |  | 150 |
| ignored | headcount_end | kit_sample_method | 19.75 | 13.49 | 5.19 |  | 150 |
| ignored | headcount_end | model | 5.91 | -0.68 | 1.60 | 0.91 | 150 |
| ignored | exits | baseline | 2.17 | -1.43 |  |  | 150 |
| ignored | exits | model | 1.60 | 0.08 |  | 0.85 | 150 |
