# CX-04 · Honest Evaluation & Risk Bands: Report

| | |
|---|---|
| **Task** | CX-04, Week 1 Day 4 · Module M1 Data Foundations & Baselines |
| **Notebook (reproduces everything)** | [`notebooks/04_evaluation_risk_bands.ipynb`](../notebooks/04_evaluation_risk_bands.ipynb), about 20-30 seconds |
| **Code** | [`cortexhr/risk.py`](../cortexhr/risk.py) (bands, lift, calibration tables) · `evaluation.calibrated_logistic()` · kit helpers `binary_report()` / `risk_bands()` |
| **Tests** | [`tests/test_risk.py`](../tests/test_risk.py): 8 tests; whole suite 66 passed |
| **Manager note** | [`CX-04_manager_note.md`](CX-04_manager_note.md) (one page, written by the notebook from live numbers) |

All scores are **out-of-fold**: each of the 2,383 people was scored by a model that never trained on them, on the CX-03 folds (identical to `cx03_oof_predictions.csv`).

## 1. Metrics table (evidence)

| Metric | Baseline (balanced LR) | Calibrated LR | Random list | In plain words |
|---|---|---|---|---|
| ROC-AUC | **0.711** | 0.712 | 0.500 | Pick one leaver and one stayer: the leaver scores higher 71 times in 100 |
| PR-AUC | **0.334** | 0.337 | 0.146 | Walking down the list, about 1 in 3 people met really leave (random: 1 in 7) |
| Precision, top 10% | **0.361** | 0.387 | 0.146 | 36% of the top 238 really left (64% stayed) |
| Recall, top 10% | **0.246** | 0.264 | 0.100 | The top 10% holds a quarter of all 349 leavers |
| F1, top 10% | 0.293 | 0.313 | 0.119 | Balance of the two; for comparing models only |
| Base rate | 0.146 | 0.146 | 0.146 | 14.6% of everyone left |

Per fold (baseline, mean ± sd): ROC-AUC 0.711 ± 0.023 · PR-AUC 0.346 ± 0.048 · precision@10% 0.374 ± 0.055 · recall@10% 0.252 ± 0.038.
Real snapshot only (383 people): ROC-AUC 0.683 · PR-AUC 0.289 · precision@10% 0.342.

**PR-AUC for a non-technical person:** *"If HR calls people from the top of the list, PR-AUC is the average hit rate along the way. Random calling finds about 15 leavers per 100 calls; our list finds about 33. A perfect list would find 100."*

## 2. Calibration: does 30% really mean 3 in 10?

![Calibration](figures/cx04_calibration.png)

| | Baseline (balanced LR) | Calibrated LR |
|---|---|---|
| Average score | 0.392 | 0.149 |
| Real leave rate | 0.146 | 0.146 |
| Brier score (lower = better) | 0.200 | **0.114** |
| Brier if everyone gets 14.6% | 0.125 | 0.125 |

**What it shows:**
* For the baseline, **no**: a score is not a probability. The top group scored 0.85 on average, but only 36% left. Groups scored about 0.30 left at about 15%.
* The cause is `class_weight="balanced"`. It makes each leaver count about 6x more in training, which inflates every score. The ranking is still good, but the raw numbers are worse than simply saying "14.6% for everyone" (Brier 0.200 vs 0.125).
* **Fix:** `CalibratedClassifierCV(method="sigmoid")` learns the score-to-probability mapping on inner folds of the training data only. Its curve follows the diagonal and its Brier score is 0.114. Ranking is unchanged (ROC-AUC 0.71), and 97% of people keep the same band.
* **Rule:** HR sees the band and the band's real leave rate, or a calibrated probability (CX-14). Never the raw baseline number.

## 3. Risk bands, counted and checked against real leavers

`risk_bands()`: High = top 10% of scores, Medium = next 20%, Low = the rest.

| Band | Employees | Real leavers | Leave rate | Share of all leavers | Lift vs average |
|---|---|---|---|---|---|
| **High** | 239 | 86 | **36.0%** | **24.6%** | 2.46x |
| **Medium** | 476 | 109 | 22.9% | 31.2% | 1.56x |
| **Low** | 1,668 | 154 | 9.2% | 44.1% | 0.63x |
| Total | 2,383 | 349 | 14.6% | 100% | 1.00x |

![Risk bands](figures/cx04_risk_bands.png)

* **Share of real leavers in the High band: 24.6%** (86 of 349). High + Medium (30% of staff) hold **56%** of leavers.
* **Low is not safe:** 154 leavers (44%) sit in the Low band.
* Real snapshot only: High 27 people, 10 leavers (37%); the same pattern on a smaller sample.

## 4. Think for yourself: lift chart

![Lift](figures/cx04_lift.png)

* A random 10% (239 people) would hold about **35** leavers. The top 10% by score holds **86**: **lift 2.5x**.
* Lift falls group by group to **0.17x** in the bottom 10% (6 leavers).
* Cumulative gains: contacting the top 10% finds 25% of leavers, the top 30% finds 56%, the top 50% finds 73%.

## 5. One-page note for managers

See [`CX-04_manager_note.md`](CX-04_manager_note.md). It covers:
* **What the score is:** a ranking of HR-record similarity to past leavers.
* **What it is not:** a verdict, a probability, a performance rating, the whole picture.
* **How to use it:** supportive check-ins, act on things the company controls, keep it confidential, record decisions.
* The sentence **"A person makes every decision; the score only supports it."**

## 6. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What is PR-AUC, simply? | The average hit rate as you work down the ranked list. Ours is 0.33; a random list is 0.15. |
| Why not accuracy? | Saying "nobody leaves" is 85% accurate and useless. We care about finding the rare leavers, so we measure precision and recall at the top of the list. |
| What does "precision 36%, recall 25% at top 10%" mean? | Of the 238 highest-scored people, 36% left. They include 25% of all leavers. |
| Does a score of 0.30 mean a 30% chance? | Not for the baseline. Balanced class weights inflate scores, and people scored about 0.30 left at about 15%. The calibrated model fixes that, so its 0.30 means about 3 in 10. |
| How were the bands checked? | Counted against real outcomes: High 36% left, Medium 23%, Low 9%. High holds 25% of leavers, which is 2.5x random. |
| How should a manager use it? | As a list for supportive conversations, never as a decision about a person. 64% of the High band stayed. |
| Is it reproducible? | Yes. One notebook re-creates the scores on the fixed CX-03 folds and rebuilds every table, chart and the note. 66 tests guard the code. |
