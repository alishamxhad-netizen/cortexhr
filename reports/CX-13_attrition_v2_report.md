# CX-13 · Attrition Model v2: Beat the Baseline Honestly

| | |
|---|---|
| **Task** | CX-13, Week 3 Day 13 · Phase 3 Advanced depth: attrition model v2 |
| **Code** | [`cortexhr/attrition.py`](../cortexhr/attrition.py): cached folds, LightGBM, nested tuning, the corrected paired t-test, versioned save / load |
| **Notebook** | [`notebooks/13_attrition_v2.ipynb`](../notebooks/13_attrition_v2.ipynb) (about 3 minutes; the tuning is most of it) |
| **Models** | [`models/attrition_v1.joblib`](../models/attrition_v1.joblib) (`attrition-v1`, in use) · [`models/attrition_v2.joblib`](../models/attrition_v2.joblib) (`attrition-v2`, challenger) · entries in [`models/models_info.json`](../models/models_info.json) |
| **Tests** | [`tests/test_attrition.py`](../tests/test_attrition.py): 13 cases; whole suite **360 passed** |
| **Evidence** | [`cx13_comparison.md`](cx13_comparison.md) (comparison table) · [`cx13_tuning_log.md`](cx13_tuning_log.md) (tuning log) · [`cx13_tuning_grid_all_folds.csv`](cx13_tuning_grid_all_folds.csv) (all 48 settings × 5 folds) · [`figures/cx13_v1_vs_v2.png`](figures/cx13_v1_vs_v2.png) · [`figures/cx13_tuning.png`](figures/cx13_tuning.png) · [`cx13_test_results.txt`](cx13_test_results.txt) |

**Result:**
* **The model:** LightGBM on the CX-02 pipeline, tuned inside each training fold of the CX-03 folds (nested cross-validation).
* **The score:** **ROC-AUC 0.718 ± 0.021**, against 0.711 ± 0.021 for the CX-03 logistic regression and the benchmark's 0.713.
* **The gain is not real enough to claim:** +0.008, p = 0.74 on the same folds; +0.007 on 25 fresh folds, p = 0.57; and none on the 383 real snapshot rows.
* **What was saved:** v2 is calibrated and saved as `attrition-v2`, a challenger. The CX-04 calibrated logistic regression is saved as `attrition-v1` and stays in use.

| Checklist | Result |
|---|---|
| Compared on the same folds | The CX-03 folds, checked row by row against `cx03_oof_predictions.csv`. The baselines re-run on them give their CX-03 scores to 4 decimals |
| Gain is real or the lack of it is explained | **The lack of it, explained:** 349 leavers (folds swing ±0.02), an almost additive pattern that logistic regression already fits, and history features real for only 383 rows (section 4) |
| Tuning log kept | [`cx13_tuning_log.md`](cx13_tuning_log.md): 5 rounds in the order I ran them, plus all 48 settings × 5 folds (section 3) |
| Model is saved with a version | `attrition-v2` and `attrition-v1`, each with settings, training-data md5, library versions and its evaluation. `load_attrition()` rebuilds a model when the installed libraries differ (section 6) |

## 1. Same pipeline, same folds

* **Same folds:** `evaluation.make_cv()` (5-fold stratified, shuffled, seed 42) puts **every row in the same validation fold as in CX-03**.
* **Same pipeline:** `attrition.fold_data()` fits the CX-02 pipeline on each fold's training rows and caches the feature tables, so a grid of models can share them. This is what `Pipeline([features, model])` does inside cross-validation.
* **The check:** re-running the CX-03 baselines on the cached folds gives exactly their CX-03 scores: Dummy 0.5000, logistic 0.7109, tree 0.6568, forest 0.7091.

## 2. LightGBM with sensible settings

* **Gradient boosting** adds small trees one after another, each one correcting the errors of the ones before.
* **LightGBM's defaults suit big data:** 31-leaf trees, 100 of them, learning rate 0.1. Here they **memorise**: training ROC-AUC **1.000**, validation **0.703**, which is below the logistic regression.
* **The sensible starting point:** small trees (2-4 leaves), a slow learning rate (0.02), and each tree seeing 80% of the rows and 50% of the columns.

## 3. Tuning, with a log (evidence: [tuning log](cx13_tuning_log.md))

| Round | What I tried | ROC-AUC | Note |
|---|---|---|---|
| 0 | LightGBM defaults | 0.703 ± 0.029 | training 1.000: memorises |
| 1 | 6 small models by hand (2-8 leaves, 300-800 trees) | 0.710-0.724 | scored on the CX-03 folds while I chose them, so **not** reported as v2; they showed where to search |
| 2 | grid A: 24 settings, nested CV | 0.723 ± 0.020 | every fold chose the grid's smallest corner (3 leaves, 300 trees), so grid B goes smaller |
| 3 | **grid B: 48 settings, nested CV = the v2 estimate** | **0.718 ± 0.021** | the best single setting scored on the outer folds is 0.726, the optimistic "winner's curse" number |
| 4 | final settings for the saved model: 3 leaves, 300 trees, at least 30 rows per leaf, no L2 | 0.726 ± 0.022 | chosen on these folds, so this score is optimistic |

**Nested CV:** for each CX-03 fold, its training rows are split again into 3 inner folds. All 48 settings are scored there and the best is picked. It is refit on the whole training part and scored **once** on the held-out fold. The held-out fold never helps choose.

**What the log shows:**
* **The settings are almost tied:** the 12 best are within 0.003 on the inner folds, less than the folds differ (±0.02). Which one "wins" is mostly noise.
* **Changing the grid moved the estimate by 0.005** (0.723 → 0.718), almost as much as v2's whole gain over the logistic regression.
* **The winner's curse:** the best of 48 settings, judged on the folds that chose it, flatters itself by 0.008 (0.726 vs 0.718).
* **Small trees win on the inner folds:** 8 leaves with 800 trees scores lowest (0.699). With 2-3 leaves the model is close to a sum of one-feature effects, which is nearly what a logistic regression is.

## 4. One comparison table (evidence: [comparison](cx13_comparison.md))

ROC-AUC is the mean ± sd over the 5 CX-03 folds, as `baseline_benchmarks` reports it. PR-AUC, the top 10% (238 people) and Brier use the out-of-fold scores of all 2,383 rows, as CX-04 did.

| Model | How scored | ROC-AUC | Benchmark | Gain vs logistic (folds won) | PR-AUC | Leavers in top 10% | Brier | Training ROC-AUC |
|---|---|---|---|---|---|---|---|---|
| Dummy (always stays) | CX-03 | 0.500 ± 0.000 | 0.500 ± 0.000 | -0.211 (0/5) | 0.146 | n/a | 0.1465 | 0.500 |
| **Logistic regression (balanced)** | CX-03 baseline | **0.711 ± 0.021** | 0.713 ± 0.010 | | 0.334 | 86 | 0.2000 | 0.825 |
| **attrition-v1**: logistic, calibrated | CX-04 | 0.712 ± 0.022 | | +0.001 (3/5) | 0.337 | 92 | 0.1137 | |
| Decision tree (depth 4) | CX-03 | 0.657 ± 0.024 | 0.650 ± 0.019 | -0.054 (0/5) | 0.254 | 86 | 0.2216 | 0.759 |
| Random forest (300 trees) | CX-03 | 0.709 ± 0.022 | 0.715 ± 0.018 | -0.002 (3/5) | 0.299 | 86 | 0.1286 | 1.000 |
| LightGBM defaults | round 0 | 0.703 ± 0.029 | | -0.008 (1/5) | 0.319 | 84 | 0.1227 | 1.000 |
| **LightGBM v2, tuned (nested CV)** | **honest v2** | **0.718 ± 0.021** | | **+0.008 (4/5)** | 0.342 | 94 | 0.1133 | 0.809 |
| LightGBM v2, final settings | optimistic | 0.726 ± 0.022 | | +0.015 (4/5) | 0.344 | 93 | 0.1131 | 0.816 |
| **attrition-v2**: final settings, calibrated | as saved (optimistic) | 0.725 ± 0.024 | | +0.014 (4/5) | 0.349 | 94 | **0.1124** | |

The Dummy scores everyone 0, so its "top 10%" is an arbitrary order of ties.

### Is the gain real?

| Check | v2 − logistic | Folds won | Corrected p-value |
|---|---|---|---|
| The 5 CX-03 folds, paired | +0.008 (folds: -0.045, +0.014, +0.004, +0.036, +0.028) | 4 of 5 | **0.74** |
| 25 fresh folds (seeds 1-5, never used for tuning) | +0.007 | 15 of 25 | **0.57** |
| The 383 real snapshot rows (real history) | 0.681 vs 0.683 | | no gain |
| The 2,000 historical rows | 0.725 vs 0.715 | | |
| The top-10% list (238 people) | 94 leavers vs 86 (vs 92 for `attrition-v1`) | more in 3 folds, the same in 1, fewer in 1 | |

* **About the test:** the p-value comes from a paired t-test with the Nadeau & Bengio (2003) correction. Cross-validation training sets overlap, so a plain t-test would claim far more certainty than the data gives.
* **Why the gain is not real enough:**
  * **Small data:** with 349 leavers the folds differ by ±0.02, so a true gain under about 0.02 cannot be shown.
  * **An almost additive pattern:** tuning picks 2-3 leaves per tree, so there are few interactions left for boosting to find beyond what logistic regression already fits.
  * **Thin history features:** attendance and payroll history is real only for the 383 snapshot rows. The other 2,000 rows get training medians. On the real rows, v2 gains nothing.
* **The switch would still matter to real people.** On the 430 employees to score in 2026, the two versions' top-10% lists share only **25 of 43** names.

### Leakage, checked again

* **v2 scores 0.72, far from the 0.90 alarm.** Its training ROC-AUC is 0.82, a normal gap; the defaults' 1.000 was memorising.
* **The top features by gain are plausible HR signals:**

  | Feature | Share of gain |
  |---|---|
  | last engagement score | 18% |
  | months since last raise | 15% |
  | commute distance | 9% |
  | tenure | 8% |
  | manager changes in 12 months | 8% |

  No exit column is among them, and no forbidden column reaches the model.
* **Positive control:** v2 plus the settlement-amount column scores **1.000**, and the alarm fires.

## 5. Calibration

| Scores (out-of-fold) | Average | Real rate | Brier | Gap per tenth (ECE) | Top tenth: score vs real |
|---|---|---|---|---|---|
| logistic, balanced (CX-03, raw) | 0.392 | 0.146 | 0.2000 | 0.245 | 0.854 vs 0.361 |
| attrition-v1 (calibrated logistic) | 0.149 | 0.146 | 0.1137 | 0.014 | 0.365 vs 0.387 |
| v2 raw (nested) | 0.145 | 0.146 | 0.1133 | 0.014 | 0.356 vs 0.395 |
| **attrition-v2 (calibrated)** | 0.153 | 0.146 | **0.1124** | **0.011** | **0.407 vs 0.395** |

The Brier score if everyone got 14.6% is 0.1250.

![v1 vs v2](figures/cx13_v1_vs_v2.png)

* **Raw v2 is right on average** (it is trained without class weights) but **too cautious at the top:** 0.36 against a real 0.40.
* **Sigmoid calibration** fixes that: 0.41 vs 0.40. It is fitted on internal folds of the training data only, as in CX-04, and gives the best Brier score of all. The saved v2 is calibrated.

## 6. Saved with a version

| File | Version | What it is | Status |
|---|---|---|---|
| `models/attrition_v1.joblib` (252 KB) | `attrition-v1` | the CX-04 calibrated logistic regression, saved for the first time | **in use (champion)** |
| `models/attrition_v2.joblib` (476 KB) | `attrition-v2` | LightGBM, 3 leaves × 300 trees, calibrated | **challenger:** saved and monitored, not shipped |

* **What each bundle holds:** the fitted pipeline (raw rows in, P(leave) out), the settings, the md5 of `attrition_dataset.csv`, the library versions, its CX-13 evaluation, and the note *"Support signal for HR review, never a decision."*
* **`models_info.json`** lists both.
* **Loading is safe across versions.** `load_attrition()` rebuilds a model from `models_info.json` when the file was pickled by another pandas, scikit-learn or LightGBM version. A pandas 3 pickle cannot even be opened by pandas 2; that is tested.
* **Saving does not churn files.** The notebook only rewrites a file when its settings or evaluation changed. `python -m cortexhr.attrition` always rebuilds.

## 7. Think for yourself: if v2 is only slightly better but much harder to explain, would you ship it?

**Not here, and here it is not even reliably better.** `attrition-v1` stays in use and `attrition-v2` runs beside it as a challenger.

1. **The gain is not proven:** +0.008 (p = 0.74), +0.007 on fresh folds (p = 0.57), and none on the real rows. In the top 10% it finds only 2 more leavers than `attrition-v1` (94 vs 92). Yet switching would change 18 of the 43 names on the 2026 list. That is a bet, not an improvement.
2. **Explaining a score is part of the product.** HR acts on it with a retention conversation or a pay review.
   * **v1** is a sum of weights × values: every score can be taken apart exactly and audited for fairness.
   * **v2** is 300 trees: it needs SHAP for every person, there are more parts to audit, and it depends on another library version.
3. **When I would ship it:** if the gain were real on new data and visible in the list HR actually works through, and if the explanations held up with HR (CX-14). v2 is less opaque than it sounds: with 3 leaves per tree it is almost additive, so SHAP explains it faithfully. An earlier conversation helps the employee, and a person reviews every case anyway.
4. **So: shadow mode.** Both versions score each new snapshot. When the real outcomes arrive, the two are compared on data neither has seen. Monitoring is CX-18; the decision and its evidence go in the model card (CX-20).

## 8. Tests (evidence: [`cx13_test_results.txt`](cx13_test_results.txt))

| Tests | What they prove |
|---|---|
| `test_the_folds_are_the_cx03_folds`, `test_cached_fold_tables_reproduce_cx03` | the same folds row by row; the cached feature tables give the CX-03 score exactly |
| `test_nested_cv_chooses_on_the_inner_folds_only`, `test_choose_final_prefers_the_simpler_model_on_a_tie`, `test_grid_has_48_settings` | tuning never looks at the held-out fold; ties go to the simpler model |
| `test_v2_scores_honestly_and_does_not_memorise`, `test_lightgbm_defaults_memorise`, `test_the_leakage_alarm_catches_a_leaky_lightgbm` | v2 in 0.70-0.75 with training ROC-AUC under 0.90; the defaults memorise; the alarm fires for a leaky v2 |
| `test_corrected_t_test_matches_the_formula` | the Nadeau-Bengio correction, and that it makes the test less certain than a plain t-test |
| `test_v2_probabilities_are_calibrated` | out-of-fold average within 0.015 of the leave rate, Brier better than the base rate, top tenth within 0.05 |
| `test_models_info_lists_both_versions`, `test_saved_versions_load_score_and_match_a_rebuild` (2) | both versions saved with the current data md5; they load, score the 430 rows of 2026, and equal a fresh build |

* **Whole suite: 360 passed.**
* **On pandas 2.2 / scikit-learn 1.7 / LightGBM 4.3:** 358 passed and 2 skipped (by design). The saved models are rebuilt on load there, and the tuning log is byte for byte the same.

## 9. Honest limits

* **No untouched test set.** Every row was used in cross-validation. The hand tries (round 1) and the grid design (round 2 → 3) looked at the CX-03 folds, which is why v2's score is the nested one. The fresh-split check reuses the same rows with new splits, so it is not new data either.
* **The final settings were chosen on the CX-03 folds,** so their 0.726 and the calibrated 0.725 are optimistic. v2's honest number is 0.718.
* **The 2026 scoring data has drifted from the training data:** v2 averages 0.115 there and v1 0.140. CX-14 has to check the bands on it.
* **Calibration was checked on the same 2,383 rows:** it is out-of-fold, but not on new data.

## 10. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What is gradient boosting? | Many small decision trees added one after another, each fixing the errors of the ones before. LightGBM does it fast. |
| Why are your trees so small? | The defaults memorised (training 1.000, validation 0.703). With 2,383 rows, 2-3 leaves per tree and a slow learning rate generalise best. |
| What is nested cross-validation? | Tuning inside each training fold, so the fold that scores the model never helped choose its settings. It stops me reporting the luckiest of 48 settings. |
| Is v2 better? | By +0.008 ROC-AUC on the same folds, but the folds swing ±0.02. p = 0.74, no gain on the real rows, so I cannot claim it. |
| Why not ship it anyway? | It is not proven better, it changes 18 of 43 names on the 2026 list, and v1's scores can be explained exactly. v2 stays as a challenger. |
| What did calibration change? | Raw v2 said 0.36 for the top tenth while 40% left; calibrated it says 0.41. Now a score is a probability HR can read. |
