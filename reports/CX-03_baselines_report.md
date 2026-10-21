# CX-03 · Attrition Baselines: Report

| | |
|---|---|
| **Task** | CX-03, Week 1 Day 3 · Module M1 Data Foundations & Baselines |
| **Code** | [`cortexhr/evaluation.py`](../cortexhr/evaluation.py) (folds, models, scoring, leakage alarm) |
| **Notebook** | [`notebooks/03_baselines.ipynb`](../notebooks/03_baselines.ipynb) |
| **Tests** | [`tests/test_evaluation.py`](../tests/test_evaluation.py): 13 tests; whole suite 58 passed |
| **Evidence** | [`cx03_benchmark_comparison.md`](cx03_benchmark_comparison.md) · [`cx03_cv_results.csv`](cx03_cv_results.csv) · [`cx03_oof_predictions.csv`](cx03_oof_predictions.csv) |

## 1. Set-up

* **y** = `left_within_12m` (349 leavers of 2,383 rows, 14.6%). **X** = the CX-02 pipeline output (139 columns).
* **Folds:** `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)`, created by one function (`make_cv()`), so **every model sees exactly the same 5 splits**. Each validation fold holds 476-477 rows with 14.5-14.7% leavers.
* **No leak through preprocessing:** each model is `Pipeline([build_pipeline(), model])`. `cross_validate` re-fits the feature pipeline on the 4 training folds inside every split, so medians, scales and categories never see the validation fold. Duplicates were removed **before** splitting.
* **Probabilities for every row:** `cross_val_predict(..., method="predict_proba")`, saved for CX-04.

## 2. Comparison table (evidence)

| Model | My ROC-AUC (± sd) | Benchmark | Gap | My PR-AUC | Bench | My recall @0.5 | Bench | My accuracy | Bench | Leakage check |
|---|---|---|---|---|---|---|---|---|---|---|
| Dummy (always stays) | 0.500 ± 0.000 | 0.500 | 0.000 | 0.146 | 0.146 | 0.000 | 0.000 | 0.854 | 0.854 | ok |
| **Logistic Regression (balanced)** | **0.711 ± 0.021** | **0.713** | -0.002 | 0.346 | 0.332 | 0.587 | 0.630 | 0.692 | 0.683 | ok |
| Decision Tree (depth 4, balanced) | 0.657 ± 0.024 | 0.650 | +0.007 | 0.260 | 0.256 | 0.536 | 0.524 | 0.683 | 0.676 | ok |
| Random Forest (300 trees, balanced) | 0.709 ± 0.022 | 0.715 | -0.006 | 0.313 | 0.336 | 0.138 | 0.089 | 0.845 | 0.854 | ok |
| LEAKY LR (+ one exit column) | 1.000 ± 0.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | **ALARM** |

![Benchmark comparison](figures/cx03_benchmark_comparison.png)

## 3. My 5-sentence note

1. The Dummy reproduces its benchmark row exactly (ROC-AUC 0.500, PR-AUC 0.146, accuracy 0.854, recall 0): it is "right" 85% of the time only because most people stay, and it never names a single leaver.
2. My logistic regression scores ROC-AUC 0.711 ± 0.021, 0.002 below the benchmark's 0.713; its PR-AUC is higher (0.346 vs 0.332) and its recall at the 0.5 cut-off is lower (0.587 vs 0.630).
3. The depth-4 tree (0.657 vs 0.650) and the random forest (0.709 vs 0.715) also land within about one standard deviation of their rows, small differences most likely caused by my slightly different cleaning, features and folds.
4. These gaps are believable because they are smaller than the fold-to-fold spread and point in no single direction, while no honest model comes near the 0.90 alarm and the deliberately leaky model jumps to 1.000 as soon as one exit column is added.
5. The one caution is that on the 383 real snapshot employees alone the score is lower (0.68, 95% interval 0.60-0.76), so the headline mostly reflects the 2,000 historical rows and I will keep reporting the snapshot separately.

## 4. Explaining the Dummy

`DummyClassifier(strategy="most_frequent")` ignores every column and always answers *stays*. Its probability of leaving is 0 for everyone.
* **Accuracy 0.854**, simply because 85.4% of people stay.
* **Recall 0**: it catches no leavers. **Precision 0**: it never says "leaves".
* **ROC-AUC 0.500**: it cannot rank anyone above anyone else.
* **PR-AUC 0.146**: the base rate, the floor for this metric.

This is the floor every model must clear. It is also why accuracy is never the headline metric here.

## 5. Scores vs yes/no predictions, and class weights

| Logistic regression | ROC-AUC | PR-AUC | Precision @0.5 | Recall @0.5 | Accuracy | Flagged as leaver @0.5 |
|---|---|---|---|---|---|---|
| `class_weight="balanced"` | 0.711 | 0.346 | 0.259 | 0.587 | 0.692 | 794 |
| no class weight | 0.712 | 0.348 | 0.505 | 0.126 | 0.852 | 92 |

* The **ranking** is the same (ROC-AUC 0.71 both).
* The **yes/no** answers are very different. Balanced weights make each leaver count about 6x more, so more people cross 0.5. That catches 59% of leavers instead of 13%.
* The unweighted model's 0.852 accuracy is the same illusion as the dummy's.
* Choosing the cut-off deliberately (top 10% = High risk) is CX-04.

## 6. Think for yourself: the decision tree

| Model | Training ROC-AUC | Validation ROC-AUC | Gap |
|---|---|---|---|
| Decision Tree (no depth limit) | 1.000 | 0.544 | **0.46** |
| Random Forest (300 trees) | 1.000 | 0.709 | 0.29 |
| Logistic Regression (balanced) | 0.825 | 0.711 | 0.11 |
| Decision Tree (depth 4) | 0.759 | 0.657 | 0.10 |

![Training vs validation](figures/cx03_train_vs_validation.png)

**Why the tree looks excellent on training data but weak in cross-validation:**
* An unlimited tree keeps splitting until every leaf is pure, so it ends up with rules that describe *single people*. On rows it has seen it is perfect (1.00).
* Those rules are mostly noise that new employees do not share, so it drops to 0.54 on validation folds, barely above the dummy.
* Limiting depth to 4 forces broad rules: worse in training (0.76), better on new people (0.66).
* The random forest is also perfect in training but holds 0.71 in validation. Averaging 300 different deep trees cancels much of their individual noise.
* **Lesson:** a training score measures memory. Only the cross-validated score measures prediction.

## 7. Extra honesty checks

| Check | ROC-AUC | Conclusion |
|---|---|---|
| Logistic regression without the CX-02 history columns | 0.711 ± 0.018 | History columns neither help nor hurt yet (84% of rows have no history) |
| Without the 42 people who had already resigned (CX-01 problem 16) | 0.712 ± 0.038 | They do not inflate the score. Keep them in training, but never put them on a risk list |
| Real snapshot rows only (383 rows, 50 leavers), out-of-fold | 0.683 (95% interval 0.60-0.76) | Lower, but uncertain; report the snapshot separately from now on |
| Historical rows only (2,000 rows, 299 leavers), out-of-fold | 0.715 (0.68-0.75) | Drives the headline number |

**Leakage alarm:** `evaluation.leakage_alarm()` flags any ROC-AUC above **0.90**. The test `test_logistic_regression_is_honest` fails if the baseline ever leaves the 0.68-0.74 band. A future leak in the pipeline would therefore break `pytest` before it could fool anyone.

## 8. What this means next

* **Baseline to beat:** logistic regression, **ROC-AUC 0.711 ± 0.021**, PR-AUC 0.346. CX-13 must beat this *on the same folds*.
* **Training vs validation gap (0.11)** for logistic regression suggests the 139 one-hot columns allow some overfitting. Tuning the regularisation strength `C` is a CX-13 lever.
* **CX-04** uses `cx03_oof_predictions.csv` (`p_logistic`) for precision/recall at the top 10%, a calibration curve and High / Medium / Low risk bands.

## 9. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What is stratified 5-fold CV? | Split the rows into 5 equal parts, each with the same 14.6% leavers. Train on 4, test on the 5th, rotate 5 times and average. Every row is tested exactly once, by a model that never saw it. |
| Why a fixed random state? | So every model is judged on the same 5 splits. Differences then come from the models, not from luck in the split. |
| Why `class_weight="balanced"`? | Leavers are rare (1 in 7). Without weights the model mostly learns "stays" and flags almost nobody at 0.5. Balanced weights make each leaver count about 6x more. |
| Scores vs yes/no? | `predict_proba` gives a ranking score (judged by ROC-AUC and PR-AUC). `predict` gives yes/no at a 0.5 cut-off (judged by precision, recall and accuracy), and those change with the cut-off. |
| Is 0.711 vs 0.713 worse? | No. The gap (0.002) is ten times smaller than the fold-to-fold spread (0.021). Statistically they are the same. |
| What if a model scored 0.95? | I would not celebrate. I would go back to the CX-01 leakage hunt. The leaky model scores 1.00 with one exit column, and the alarm and tests are there to catch it. |
| Why does `cross_val_predict` matter? | It gives each person a probability from a model that did not train on them. Those are the honest scores CX-04 turns into risk bands. |
