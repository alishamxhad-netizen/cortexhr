# CX-13 · Attrition v2 vs the baselines (the same 5 CX-03 folds)

ROC-AUC = mean ± sd over the 5 validation folds (as baseline_benchmarks). PR-AUC, top-10% and Brier = out-of-fold scores of all 2,383 rows (as CX-04). Gain = paired, fold minus fold, vs the CX-03 logistic regression.

| model | how it was scored | ROC-AUC | benchmark ROC-AUC | gain vs logistic (folds won) | PR-AUC | top-10% precision | leavers in top 10% | Brier | training ROC-AUC |
|---|---|---|---|---|---|---|---|---|---|
| Dummy (always stays) | CX-03 | 0.500 ± 0.000 | 0.500 ± 0.000 | -0.211 (0/5) | 0.146 | 0.097 | 23 | 0.1465 | 0.5 |
| Logistic Regression (balanced) | CX-03 baseline | 0.711 ± 0.021 | 0.713 ± 0.010 |  | 0.334 | 0.361 | 86 | 0.2 | 0.825 |
| attrition-v1: logistic regression, calibrated | CX-04 = v1 | 0.712 ± 0.022 |  | +0.001 (3/5) | 0.337 | 0.387 | 92 | 0.1137 |  |
| Decision Tree (depth 4, balanced) | CX-03 | 0.657 ± 0.024 | 0.650 ± 0.019 | -0.054 (0/5) | 0.254 | 0.361 | 86 | 0.2216 | 0.759 |
| Random Forest (300 trees, balanced) | CX-03 | 0.709 ± 0.022 | 0.715 ± 0.018 | -0.002 (3/5) | 0.299 | 0.361 | 86 | 0.1286 | 1 |
| LightGBM defaults | round 0 | 0.703 ± 0.029 |  | -0.008 (1/5) | 0.319 | 0.353 | 84 | 0.1227 | 1 |
| LightGBM v2, tuned (nested CV) | honest v2 estimate | 0.718 ± 0.021 |  | +0.008 (4/5) | 0.342 | 0.395 | 94 | 0.1133 | 0.809 |
| LightGBM v2, final settings | optimistic (chosen on these folds) | 0.726 ± 0.022 |  | +0.015 (4/5) | 0.344 | 0.391 | 93 | 0.1131 | 0.816 |
| attrition-v2: LightGBM, final settings, calibrated | as saved (optimistic) | 0.725 ± 0.024 |  | +0.014 (4/5) | 0.349 | 0.395 | 94 | 0.1124 |  |

## Is the gain real?

### Paired on the CX-03 folds

| fold | logistic (CX-03) | v2 (nested) | gain | leavers in fold top 10%: logistic | v2 |
|---|---|---|---|---|---|
| 1 | 0.7357 | 0.6907 | -0.0449 | 17 | 17 |
| 2 | 0.7356 | 0.7497 | 0.0141 | 21 | 22 |
| 3 | 0.7 | 0.7037 | 0.0036 | 17 | 19 |
| 4 | 0.6937 | 0.7301 | 0.0364 | 19 | 17 |
| 5 | 0.6893 | 0.7177 | 0.0284 | 14 | 21 |

Corrected paired t-test (Nadeau & Bengio): {'folds': 5, 'mean_gain': 0.0075, 'sd': 0.0319, 'folds_won': 4, 't': 0.35, 'p_value': 0.743}

### 25 fresh folds (seeds 1-5, never used for tuning)

| seed | logistic | v2 | gain |
|---|---|---|---|
| 1 | 0.7239 | 0.7196 | -0.0044 |
| 2 | 0.7226 | 0.7277 | 0.0051 |
| 3 | 0.7182 | 0.7343 | 0.0161 |
| 4 | 0.7218 | 0.726 | 0.0042 |
| 5 | 0.7102 | 0.7241 | 0.0139 |

Corrected paired t-test: {'folds': 25, 'mean_gain': 0.007, 'sd': 0.0227, 'folds_won': 15, 't': 0.57, 'p_value': 0.573}

### By source

| rows | employees | leavers | logistic ROC-AUC | v2 ROC-AUC |
|---|---|---|---|---|
| master_employee_snapshot (real, with history) | 383 | 50 | 0.683 | 0.681 |
| historical_extension | 2000 | 299 | 0.715 | 0.725 |

## Calibration (out-of-fold)

| scores | average score | real leave rate | Brier (lower = better) | Brier if everyone got 14.6% | average gap per tenth (ECE) | top tenth: score vs real |
|---|---|---|---|---|---|---|
| logistic, balanced (CX-03, raw) | 0.392 | 0.146 | 0.2 | 0.125 | 0.245 | 0.854 vs 0.361 |
| attrition-v1 (calibrated logistic) | 0.149 | 0.146 | 0.1137 | 0.125 | 0.014 | 0.365 vs 0.387 |
| v2 raw (nested) | 0.145 | 0.146 | 0.1133 | 0.125 | 0.014 | 0.356 vs 0.395 |
| attrition-v2 (calibrated) | 0.153 | 0.146 | 0.1124 | 0.125 | 0.011 | 0.407 vs 0.395 |
