# Model Card: Pay band recommender · `pay-band-1.0` (CX-20)

| | |
|---|---|
| **Status** | **In use.** It serves `POST /v1/pay/band`, `GET /v1/pay/roles`, the console's *Pay bands* tab, the chat's salary-band answers and the monitor's pay-gap check |
| **Built in** | CX-15 (model and fairness), CX-17 (API), CX-18 (monitored) |
| **Evidence** | [CX-15 report](../../reports/CX-15_pay_bands_report.md) · [metrics](../../reports/cx15_metrics.md) · [gap table](../../reports/cx15_gap_table.md) · [band examples](../../reports/cx15_band_examples.md) · [predictions frozen before the vault](../../reports/cx15_predictions_before_vault.csv) |

## Purpose
Recommend an offer range (**low, mid, high**) for a candidate. It uses only the role, the job level and the candidate's prior experience, and keeps the range inside the role's 2026 band, as advice for the hiring manager and HR.

## Not for
* **Setting pay without a person.** HR and the hiring manager decide.
* **Any personal detail:** gender, age, a career gap, background. The API **refuses** a request that sends one.
* **Judging current employees' salaries.** It was trained on hiring offers, not on pay after years in a role.
* **Roles without a 2026 band.** HR sets a band first.

## Data
* **Training:** `salary_training`, **2,934 past offers**, hired January 2012 to October 2026, across 47 roles (each with at least 5 hires) and job levels 1-5.
* **Target:** offers made comparable over time: `offer_2026 = offered_annual_fixed / market_index` (pay inflation about 5.5% a year, relative to April 2026). In raw rupees only 51.8% of past offers sit inside their role's 2026 band; in 2026 rupees, 99.3% do.
* **Inputs:** the log of the role's band midpoint, the job level and prior experience.
* **Excluded:**
  * **career gap:** a documented penalty in past offers, neutralised;
  * **location, education, skills:** each tested and each worse (MAE Rs 65,215 to 65,312);
  * **skills count:** noise;
  * **the data source** column;
  * **gender and age:** not in the data. They are in the vault only.
* **Vault:** `unlock_CX-15` (gender: 1,652 male, 1,222 female, 60 other; age groups). It was opened **after** the predictions had been frozen, and used only to measure gaps.

## Method
* **Model:** a linear model on the log of `offer_2026`, with the 3 inputs.
* **Neutralising the career gap:** the career-gap term is fitted, so that it does not leak into the other coefficients, then **set to 0 at prediction**. Every candidate is advised as if they had no gap.
* **The range:** low = mid × 0.900 and high = mid × 1.106. These are quantiles of past offers with the career-gap penalty removed, so 80% of comparable offers fall inside. The range is kept inside the role's 2026 band and rounded to Rs 5,000.
* **Validation:** 5-fold cross-validation (shuffled, seed 42), and a time split: trained up to 2022, tested on 2023-2026.
* **Saved:** as plain JSON numbers, not a pickle, so any Python can read it.

## Metrics

| Model | Out-of-fold MAE | R² | Note |
|---|---|---|---|
| **"Average by role" baseline** | Rs 67,127 | 0.980 | the simple rule to beat |
| Band midpoint | Rs 66,628 | | |
| LightGBM, best settings | Rs 66,534 | | |
| Copy history, career-gap penalty kept | Rs 64,846 | | more accurate because it repeats the unfairness: not used |
| **`pay-band-1.0`, career gap neutralised** | **Rs 65,123** | **0.982** | better than the baseline in **5 of 5 folds** (corrected p = 0.06) |

* **Time split** (up to 2022 → 2023-2026): Rs 67,242 against the baseline's Rs 70,887.
* **The range:** 80.0% of comparable past offers fall inside low-high (79.9% measured).
* **The price of fairness:** neutralising the career gap costs Rs 277 of MAE against copying history.
* **Re-run on 20 Nov 2026:** every CX-15 table came out the same.

## Explanations
* **Traceable answers:** each answer shows the range, the role's 2026 band and **how many past hires** the advice rests on, plus a note that a person decides.
* **Worked example:** R002 with 4 years of prior experience → **Rs 4,60,000 / 5,10,000 / 5,65,000**, based on 279 past hires in the role. The live smoke test and the console show the same numbers.

## Fairness
Gaps are in percentage points of the role's band midpoint, group A minus group B.

| Comparison | Past offers (history) | Like for like (history) | `pay-band-1.0` |
|---|---|---|---|
| Women vs men | **−1.38** | −1.23 (p < 0.001) | **+0.03** |
| Other vs men | +0.02 | −0.26 | −0.03 |
| Career gap 1-6 months vs none | −1.26 | −1.61 | +0.05 |
| Career gap 7-12 months vs none | −2.15 | −3.21 (p < 0.001) | −0.04 |
| Career gap 13-36 months vs none | **−3.60** | −3.81 (p < 0.001) | **+0.04** |

* **History is unfair; the recommendation is not.** On past offers at the same level, experience and gap, women were offered 1.14% less (p = 0.0002), and each month of career gap cost 0.127%.
* **By age:** under 25 vs 25-34 is −0.38, and 35-44 vs 25-34 is +1.25. Experience is an input, and it rises with age; like for like, the 35-44 gap is +0.80.
* **Pay-equity review candidates:** past offers below the recommended band. Women 13.3% vs men 8.7%; career gaps of 7-12 months 17.2%, of 13-36 months 17.3%.
* **Not shipped:** removing gender's pull on the general level of offers needs gender at training time. It would raise the average from 0.9917 to 0.996 of the band midpoint, with the same MAE. That decision is recommended to HR and legal.
* **Monitored:** the pay-gap check runs in every monitor run (CX-18): OK. Gender is checked only in the scheduled job, from a secret, never in the live service.

## Limits & risks
* **Needs a 2026 band for each role:** there are 47 today. A new role needs HR to set a band first.
* **The market index is an assumption** (about 5.5% a year). If inflation changes, the 2026 rupees drift.
* **Offers, not salaries:** the model learned from what was offered at hiring, so it says nothing about pay after years in a role.
* **Experience must be 0-45 years.** The API refuses anything outside that.
* **The general level still carries history** (0.9917 of the band midpoint; see Fairness).
* **Drift signs to watch:** new offers drifting away from the band midpoint, the share of offers outside the recommended band, a change in the market index, and a gap in the monitor's pay check moving past 0.5 points (WATCH) or 1.0 (ALERT).

## Version & owner
* **Version:** `pay-band-1.0` (CX-15). Trained on `salary_training` (2,934 offers, 2012-2026); out-of-fold MAE Rs 65,123; band coverage 0.7996.
* **File:** `models/pay_band_v1.json` (10 KB: plain numbers, no pickle). It records its status, inputs, exclusions and the 47 roles' bands.
* **Owner:** Shamshad Ali · card written 20 Nov 2026.
