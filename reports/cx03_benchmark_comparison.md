# CX-03 · Baselines vs baseline_benchmarks

Stratified 5-fold CV (random_state=42), same folds for every model, feature pipeline re-fitted in every fold.

| model | my_roc_auc | my_sd | bench_roc_auc | bench_sd | gap | my_pr_auc | bench_pr_auc | my_recall | bench_recall | my_accuracy | bench_accuracy | leakage_check |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Dummy (always stays) | 0.500 | 0.000 | 0.500 | 0.000 | 0.000 | 0.146 | 0.146 | 0.000 | 0.000 | 0.854 | 0.854 | ok |
| Logistic Regression (balanced) | 0.711 | 0.021 | 0.713 | 0.010 | -0.002 | 0.346 | 0.332 | 0.587 | 0.630 | 0.692 | 0.683 | ok |
| Decision Tree (depth 4, balanced) | 0.657 | 0.024 | 0.650 | 0.019 | 0.007 | 0.260 | 0.256 | 0.536 | 0.524 | 0.683 | 0.676 | ok |
| Random Forest (300 trees, balanced) | 0.709 | 0.022 | 0.715 | 0.018 | -0.006 | 0.313 | 0.336 | 0.138 | 0.089 | 0.845 | 0.854 | ok |
| LEAKY Logistic Regression (+ exit column) | 1.000 | 0.000 | 1.000 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | ALARM: too good to be true, hunt for leakage |

## My 5-sentence note

1. The Dummy reproduces its benchmark row exactly (ROC-AUC 0.500, PR-AUC 0.146, accuracy 0.854, recall 0): it is 'right' 85% of the time only because most people stay, and it never names a single leaver.
2. My logistic regression scores ROC-AUC 0.711 ± 0.021, 0.002 below the benchmark's 0.713; its PR-AUC is higher (0.346 vs 0.332) and its recall at the 0.5 cut-off is lower (0.587 vs 0.630).
3. The depth-4 tree (0.657 vs 0.650) and the random forest (0.709 vs 0.715) also land within about one standard deviation of their rows, small differences most likely caused by my slightly different cleaning, features and folds.
4. These gaps are believable because they are smaller than the fold-to-fold spread and point in no single direction, while no honest model comes near the 0.90 alarm and the deliberately leaky model jumps to 1.000 as soon as one exit column is added.
5. The one caution is that on the 383 real snapshot employees alone the score is lower (0.68, 95% interval 0.60 - 0.76), so the headline mostly reflects the 2,000 historical rows and I will keep reporting the snapshot separately.
