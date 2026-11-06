# CX-15 · Recommend Fair Pay Bands

| | |
|---|---|
| **Task** | CX-15, Week 3 Day 15 · Phase 3 Advanced depth: a pay-band recommender with accuracy and fairness results |
| **Code** | [`cortexhr/pay.py`](../cortexhr/pay.py): the 2026-rupee target, the baseline and the models, cross-validated metrics, the band, `PayBandRecommender` (saved as JSON) |
| **Notebook** | [`notebooks/15_pay_bands.ipynb`](../notebooks/15_pay_bands.ipynb) (about 15 seconds; step 4 needs the vault folder) |
| **Model** | [`models/pay_band_v1.json`](../models/pay_band_v1.json), version `pay-band-1.0`: plain numbers, no pickle |
| **Tests** | [`tests/test_pay.py`](../tests/test_pay.py): 14 tests; whole suite **389 passed** |
| **Evidence** | [`cx15_metrics.md`](cx15_metrics.md) (metrics table) · [`cx15_gap_table.md`](cx15_gap_table.md) (gap table) · [`figures/cx15_gaps.png`](figures/cx15_gaps.png) · [`cx15_band_examples.md`](cx15_band_examples.md) · [`cx15_predictions_before_vault.csv`](cx15_predictions_before_vault.csv) · [`cx15_test_results.txt`](cx15_test_results.txt) |

**Result:**
* **A recommender** that takes a role and a candidate's prior experience and returns **low / mid / high** inside the role's 2026 band, with a note that a person decides.
* **Compared with the "average by role" baseline,** it misses by Rs 65,123 instead of Rs 67,127 and wins all 5 folds.
* **History is unfair; the recommendation is not.** Past offers were 1.4 points lower for women and 3.6 points lower after long career breaks. The recommendation shows **no** gap by gender or career gap.

| Checklist | Result |
|---|---|
| Compared with the simple baseline | **Average by role: MAE Rs 67,127, R² 0.980.** Shipped linear model: **Rs 65,123, R² 0.982**, better in 5 of 5 folds (corrected p = 0.06). Gradient boosting: Rs 66,534 at best. Trained up to 2022 and tested on 2023-2026: Rs 67,242 vs 70,887 (section 2) |
| Group gaps measured and explained | `group_gap()` on past offers and on every model, by gender, career gap and age, plus like-for-like gaps with shuffle tests. Past offers: women -1.38 points (like for like -1.23, p < 0.001), 13-36 months' gap -3.60. Shipped model: +0.03 and +0.04 (section 4) |
| Output is a range, not one number | low / mid / high = mid × 0.900 to × 1.106, kept inside the role's 2026 band, rounded to Rs 5,000; 80.0% of comparable past offers fall inside (section 5) |
| Limits are written down | section 7 |

## 1. The target and the features

**First, the offers had to be made comparable.**
* The offers run from 2012 to 2026. `market_index` is pay inflation relative to April 2026 (5.5% a year).
* So the target is **`offer_2026 = offered_annual_fixed / market_index`**.
* In raw rupees only **51.8%** of past offers sit inside their role's 2026 band. In 2026 rupees, **99.3%** do.

**Then, job-related features only:**

| Column | Decision | Why |
|---|---|---|
| role → `band_mid_2026` | **use** | the role sets the pay band: by far the biggest factor |
| `job_level` | **use** | seniority within the band |
| `prior_experience_years` | **use** | what the person brings to the job (+0.79% per year) |
| `career_gap_months` | left out | a past pay penalty on career breaks (the data dictionary calls it a planted bias), not a job requirement. It would lower MAE to 64,846, only by copying the penalty |
| `skills_count` | left out | a noise variable (data dictionary); MAE goes up |
| `work_location`, `highest_education` | left out | MAE goes up (65,307 and 65,312 against 65,192), and both can stand in for where someone comes from |
| `hire_year`, `source` | left out | when or where the row came from, not about the job |
| gender, age | never inputs | only in the vault, to measure gaps |

## 2. The metrics table (evidence: [`cx15_metrics.md`](cx15_metrics.md))

5-fold cross-validation (shuffled, seed 42): every offer is predicted by a model that never saw it. "vs baseline" is the MAE saved per hire, paired by fold, with the corrected t-test from CX-13.

| Model | MAE (Rs) | R² | R² inside a role | vs baseline |
|---|---|---|---|---|
| Average by role, raw rupees (no market index) | 1,83,025 | 0.891 | -5.009 | -1,15,900 (0/5) |
| **Average by role (the baseline)** | **67,127** | **0.980** | -0.017 | |
| Band midpoint (the company's own answer) | 66,628 | 0.981 | -0.010 | +499 (2/5, p = 0.56) |
| Linear: band midpoint + level + experience | 65,192 | 0.982 | 0.031 | +1,936 (5/5, p = 0.06) |
| Gradient boosting (LightGBM), defaults | 68,253 | 0.980 | -0.048 | -1,126 (1/5, p = 0.19) |
| Gradient boosting (LightGBM), small trees | 66,534 | 0.981 | 0.002 | +593 (4/5, p = 0.28) |
| Linear + career gap (copies history: comparison only) | 64,846 | 0.982 | 0.042 | +2,282 (5/5, p = 0.06) |
| **SHIPPED: linear, career-gap penalty removed** | **65,123** | **0.982** | **0.032** | **+2,005 (5/5, p = 0.06)** |

**What it means:**
* **The market index is the biggest win.** Averaging raw rupees misses by Rs 1.83 lakh. The same average in 2026 rupees misses by Rs 67,127.
* **R² of 0.98 is almost all "which role".** Band midpoints run from Rs 2.6 lakh to Rs 38 lakh, so the role alone explains most of the spread.
  * Inside a role the best model explains about **3%** of why one person was offered more than another.
  * The rest (negotiation, timing, what a CV does not show) is not in the data. That is why the answer is a range.
* **Linear beats the baseline by about Rs 2,000 a hire** and wins every fold. With 5 folds the corrected test gives p = 0.06: likely real, not proven.
* **Gradient boosting does not help.** Its defaults overfit and do worse than the baseline; small trees only match it. With one strong input (the band) and one weak one (experience) there are no interactions for trees to find. Linear is also easier to explain and to check for fairness.
* **Over time:** trained on 2012-2022 hires (1,620) and tested on 2023-2026 (1,314), the shipped model misses by Rs 67,242 and the baseline by Rs 70,887.

## 3. Freezing the predictions before the vault

The out-of-fold predictions of every model went to [`cx15_predictions_before_vault.csv`](cx15_predictions_before_vault.csv) **before** `unlock_CX-15` was read. After reading it, the notebook checks that the file is unchanged. A test also checks it against the code. Gender and age were used only to **measure**.

## 4. The gap table (evidence: [`cx15_gap_table.md`](cx15_gap_table.md), [chart](figures/cx15_gaps.png))

**How the gaps are measured:**
* Each gap is in percentage points of the role's band midpoint, so roles of every size count equally.
* Group means come from `cortexhr_helpers.group_gap()`.
* "Like for like" compares people in the same role and experience band (`fairness.matched_gap`). Its p comes from 1,000 shuffles of the group labels inside those groups.

| Compare | People | Past offers | Baseline | Linear | Copies history | **Shipped** | History, like for like (p) |
|---|---|---|---|---|---|---|---|
| Female vs Male | 1,222 vs 1,652 | **-1.38** | -0.08 | +0.03 | -0.34 | **+0.03** | -1.23 (< 0.001) |
| Other vs Male | 60 vs 1,652 | +0.02 | +0.02 | -0.03 | -0.04 | -0.03 | -0.26 (0.82) |
| 1-6 months' gap vs none | 124 vs 2,549 | -1.26 | +0.10 | +0.05 | -0.57 | +0.05 | -1.61 (0.08) |
| 7-12 months vs none | 122 vs 2,549 | -2.15 | -0.08 | -0.04 | -1.55 | -0.04 | -3.21 (< 0.001) |
| 13-36 months vs none | 139 vs 2,549 | **-3.60** | -0.05 | +0.05 | **-3.60** | **+0.04** | -3.81 (< 0.001) |
| age < 25 vs 25-34 | 1,037 vs 1,708 | -0.21 | +0.35 | -0.40 | -0.32 | -0.38 | +0.46 (0.44) |
| age 35-44 vs 25-34 | 189 vs 1,708 | +1.29 | -0.24 | +1.24 | +1.07 | +1.25 | -0.23 (0.88) |

![Past offers penalised women and career breaks; the recommendation does not](figures/cx15_gaps.png)

**What the gaps mean:**
* **Women were offered less in the past:** 98.4% of the band midpoint against 99.8% for men. Like for like it is 1.2 points, and a shuffle never produced a gap that large.
* **Part of that gap is career breaks.** 24% of women had a gap before joining, against 5% of men, and past offers fell about 0.13-0.15% per month of gap.
* **Part is not.** With level, experience and career gap held equal, women were still offered **1.14% less** (p = 0.0002). That is a direct gender penalty in the history.
* **A career-gap penalty falls mostly on women,** so even without gender it is unfair in its effect (indirect discrimination).
* **The models cannot see gender or the career gap.** Two people with the same role, level and experience always get the same recommendation, so the shipped model's gaps are near 0.
* **Copying history brings the penalty back.** The model that uses the career gap reproduces the full 3.6 points for long breaks, and about a quarter of the gender gap.
* **The age gaps come from experience.** Like for like, past offers show no age gap. The model's +1.25 points for 35-44 comes only from experience, paid at +0.8% a year.

**What I changed:**
1. **Inputs are job-related only.** Gender and the career gap are never inputs, and neither are skills count, location, education or source.
2. **The career-gap penalty is fitted, then switched off.**
   * Leaving the column out already gives equal treatment. But the penalty still pulled down the history the model learns from: 13% of hires had a gap, so the fit came out about 0.3% low for everyone.
   * The shipped model fits the penalty as a **training-only term** and sets it to 0 when predicting. Everyone is recommended what a hire *without* the penalty was offered.
   * This raised the average recommendation from 98.9% to 99.2% of the midpoint and **cost no accuracy** (MAE 65,123 vs 65,192).
3. **The gender penalty is for HR and legal to decide.** The same correction lifts the level to 99.6% at no cost in accuracy, but it needs gender in the training data, so I recommend it rather than ship it.
4. **The band is checked by group** (section 5), and past offers below it are flagged for a pay-equity review.

## 5. The band: low, mid, high (evidence: [`cx15_band_examples.md`](cx15_band_examples.md))

**How it is built:**
* **mid** = the shipped model's prediction.
* **low / high** = mid × the 10th / 90th percentile of how far real offers sat from the out-of-fold prediction: **× 0.900 and × 1.106**.
  * The spread is measured on offers with the career-gap penalty taken out, so a past penalty does not stretch the band downwards.
* All three stay inside the role's 2026 band and are rounded to Rs 5,000.
* `market_index` can be passed for offers after April 2026.

| Role | Level | Experience | Low | Mid | High | Role band 2026 (min / mid / max) |
|---|---|---|---|---|---|---|
| R002 | 1 | 0 years | 4,45,000 | 4,95,000 | 5,45,000 | 4,00,000 / 5,00,000 / 6,50,000 |
| R002 | 1 | 4 years | 4,60,000 | 5,10,000 | 5,65,000 | 4,00,000 / 5,00,000 / 6,50,000 |
| R051 | 2 | 3 years | 4,00,000 | 4,45,000 | 4,95,000 | 3,60,000 / 4,50,000 / 5,85,000 |
| R007 | 4 | 17 years | 23,40,000 | 26,00,000 | 28,80,000 | 20,00,000 / 25,00,000 / 32,50,000 |
| R008 | 5 | 12 years | 33,30,000 | 36,95,000 | 40,90,000 | 30,40,000 / 38,00,000 / 49,40,000 |

**Coverage:** 80.0% of comparable offers fall inside the band (79.9% of actual past offers).

**Where past offers sit against it:**

| Group | Hires | Inside | Below | Above |
|---|---|---|---|---|
| Male | 1,652 | 80.9% | 8.7% | 10.4% |
| Female | 1,222 | 78.3% | **13.3%** | 8.3% |
| Other | 60 | 85.0% | 3.3% | 11.7% |
| no career gap | 2,549 | 80.1% | 9.7% | 10.1% |
| 1-6 months | 124 | 81.5% | 12.9% | 5.6% |
| 7-12 months | 122 | 74.6% | **17.2%** | 8.2% |
| 13-36 months | 139 | 79.1% | **17.3%** | 3.6% |

**Reading it:** the band is the same for everyone with the same job inputs, so more of women's and career-gap hires' *past* offers fall below it. That is the old penalty showing. Those people are candidates for a **pay-equity review** of their current pay, which is a human decision.

## 6. Think for yourself: if women in the data were paid less in the past, should the model copy that? What would I do?

**No. A model that copies history turns a past injustice into a rule for the future.**
* The data shows women were offered 1.14% less than men with the same level, experience and career gap. A model trained on "what we used to pay" learns that.
* **Leaving gender out is not enough.** Proxies carry the bias: the career gap falls on women five times as often. And a penalty in the training data pulls down the level the model learns for everyone.

**What I would do (and did):**
1. **Job-related inputs only:** role, level, experience. The same job and experience give the same band, whoever asks. That is equal treatment, the CX-12 lesson.
2. **Remove known penalties from what the model learns:** fit them as training-only terms, then set them to 0. Done for the career gap. For gender, I would do it with HR and legal agreeing, because it means using gender data in training.
3. **Give a band, not a number, and check it per group.** It is advice for the hiring manager and HR, who make the final decision, and the note says so on every recommendation.
4. **Use the model to find past unfairness, not repeat it.** People whose past offers sit below the band go to a pay-equity review.
5. **Measure again on every new batch of offers** (CX-18 monitoring), so new offers do not reopen the gap.

**"But the fair model is less accurate."** Against biased history, a fair model will always look slightly worse at reproducing the past. Here removing the career-gap penalty cost nothing. Where there is a cost, the CX-12 question applies: *less accurate at what?* Being accurate at repeating a pay penalty is not a goal.

## 7. Limits

1. **It learns from history.** The band says what comparable people were offered, not what a job is worth. Inside a role only about 3% of the differences are explained.
2. **Only known penalties are removed.** The career gap is documented; the gender penalty showed up only with the vault. Unmeasured penalties (for example by background) could still sit in the history and in the band's level.
3. **Job-related inputs can carry past inequality too.** Experience is fair to pay for, but people with career breaks have less of it.
4. **One market index for every role:** 5.5% a year. Fast-moving skills may have moved more.
5. **Small roles** (5 hires at least) lean on the company's band more than on data.
6. **Thin groups:** gender is Male / Female / Other only (60 Other hires), and there is no data on disability, caste, religion or region, so those gaps cannot be checked.
7. **Roles without a 2026 band** get an error, not a guess: HR sets the band first.
8. **The output is advice.** The final offer stays with a manager and HR.

## 8. Tests (evidence: [`cx15_test_results.txt`](cx15_test_results.txt))

| Tests | What they prove |
|---|---|
| `test_target_is_the_offer_in_2026_rupees`, `test_excluded_columns_are_never_inputs` | the target conversion (99% inside the band, against 52% raw); the model's inputs are exactly the 3 job-related ones plus the training-only career-gap term |
| `test_same_job_inputs_give_the_same_band_whoever_asks`, `test_the_penalty_is_neutralised_not_copied` | changing gender, career gap, location, education or skills never changes a prediction, and there is no way to pass gender; the copy-history model would cut 24 months' gap by more than 3% |
| `test_linear_beats_the_average_by_role_baseline`, `test_raw_rupee_baseline_is_far_worse` | better than the baseline in every fold; within-role R² stays honest (0-10%) |
| `test_band_is_a_range_inside_the_role_band`, `test_band_covers_about_80_percent_of_comparable_offers`, `test_more_experience_never_lowers_the_band`, `test_market_index_scales_a_later_offer`, `test_bad_requests_raise_clear_errors` | the checklist: always a range, inside the role band, about 80% coverage; sensible and clear errors |
| `test_formula_and_json_give_the_sklearn_answer`, `test_saved_model_file_is_the_current_fit`, `test_predictions_were_frozen_before_the_vault` | the saved JSON reproduces the model; the evidence files are current |

* **Whole suite: 389 passed.**
* **On pandas 2.2 / scikit-learn 1.7 / LightGBM 4.3:** 387 passed and 2 skipped (by design). The notebook writes **byte-identical** evidence and model file, because the model is a JSON of numbers.
* **`requirements.txt` now says `statsmodels>=0.14.5`:** 0.14.4 cannot run with SciPy 1.16+.

## 9. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| Why divide by the market index? | An offer from 2012 was made at 2012 prices. In 2026 rupees, 99% of offers sit inside their band; in raw rupees only half do. |
| Why not use the career gap if it improves accuracy? | It improves the fit only by copying a past penalty that falls mostly on women. Being accurate at repeating a penalty is not a goal. |
| What does "neutralised" mean? | The model learns the career-gap penalty while training, so it cannot hide in the other numbers, and then it is set to 0 for everyone. |
| R² is 0.98: is it nearly perfect? | No. Almost all of that is "which role". Inside a role the model explains about 3%, which is why it gives a range. |
| Why not gradient boosting? | It did not beat the baseline: the pattern is one strong input plus a small straight-line effect, which a linear model captures and anyone can check. |
| Who decides the offer? | The hiring manager and HR. The band is advice, and every recommendation says so. |
