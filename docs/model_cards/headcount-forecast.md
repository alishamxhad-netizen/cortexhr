# Model Card: Headcount and exits forecast · `headcount-flow-1.0` (CX-20)

| | |
|---|---|
| **Status** | **In use.** It serves `GET /v1/forecast`: headcount for the company (`ALL`) and departments D01-D10; exits, hires and the monthly attrition rate for the company. It also feeds the console's *Forecast* tab and the chat's forecast answers |
| **Built in** | CX-16 (model, backtests), CX-17 (API) |
| **Evidence** | [CX-16 report](../../reports/CX-16_forecast_report.md) · [backtest table](../../reports/cx16_backtest.md) · [forecast table](../../reports/cx16_forecast.md) · [forecast chart](../../reports/figures/cx16_forecast.png) · [the 84 rows](../../reports/cx16_forecast_2026-10_to_2027-03.csv) |

## Purpose
Forecast the next 6 months of headcount (and the company's hires, exits and attrition rate) with an **80% range**, for workforce planning.

## Not for
* **Anything about a person:** no person is in it, only totals.
* **A promise or a budget figure without a planner.** The range matters as much as the middle number.
* **More than 6 months ahead,** or a future with events it does not know. A freeze, a hiring drive or a pay change in the forecast months must be entered as a scenario.

## Data
* `monthly_headcount_history`: 972 rows, the company and departments D00-D10 for each of **81 months, January 2020 to September 2026**.
* **Checked:** `headcount_end = headcount_start + hires − exits` holds in every month, and the departments add up to the company. D00, a one-person department, is skipped.
* `workforce_events`, 9 events:
  * the April-June 2020 hiring freeze;
  * 4 hiring drives;
  * 4 pay or policy changes (increments, hybrid work, appraisals, bonus).

## Method
* **Hires and exits are forecast separately:**
  * hires with a negative binomial model;
  * exits as a rate per person (Poisson);
  * each with a yearly season (2 harmonics) and event terms for freezes, hiring drives and pay or policy months;
  * recent months weighted more, with a half-life of 36 months;
  * freeze months left out of the hires model.
* **4,000 simulated futures:** each path adds hires and subtracts exits month by month, so `start + hires − exits` always holds. The 80% range is the 10th to 90th percentile.
* **Departments** are forecast the same way, then scaled by 1.001-1.003 so that they add up to the company.
* **Validation:**
  * the official holdout: fitted to March 2026, then forecasting April-September 2026;
  * 31 rolling windows, the design chosen on the 25 earlier windows only.

## Metrics
MAE in people (headcount), against two baselines.

| Test | Baseline (same change as last year) | Kit sample method | **`headcount-flow-1.0`** |
|---|---|---|---|
| **Official holdout** (6 months, Apr-Sep 2026) | **4.3** | 8.2 | 8.9 (5 of 6 months inside the range) |
| **31 rolling windows** | 9.2 | 18.9 | **5.7** (wins 22 of 31; the 80% range held 91%) |
| Exits a month (31 windows) | 2.1 | n/a | **1.6** |

* **The official test went to the baseline.** The model forecast too low in every one of those 6 months (bias −8.9), because hiring picked up in 2026: 17 hires in September, the last month.
* **Over 31 windows it is clearly better,** and its range is honest (91% coverage for an 80% range). It also beats the baseline in all 10 departments.
* **Re-run on 20 Nov 2026:** every CX-16 table came out the same.

## Explanations
* **Event effects** (multipliers, 80% range):
  * a hiring drive raises hires × 1.19 (0.93-1.54);
  * the 2020 freeze lowered exits × 0.63;
  * pay or policy months show no clear effect on exits (× 0.89).
* **Seasons, as the model learns them from the history:** hires peak in June, January, July and September; exits peak in May, March and December.
* **The forecast:** **442.8 people in October 2026 (80% range 438-448), rising to 449.2 in March 2027 (434-465)**, from 441 at the end of September 2026. That is about 42 hires and 34 exits over the six months, with a monthly attrition rate of 1.10-1.45%.
* **A scenario:** a hiring drive in January-February 2027 would give about 452 by March.

## Fairness
* **Totals only:** no person's data or score is in the output.
* **Small departments** get wide ranges, so the department forecasts should be read as ranges, not points.

## Limits & risks
* **It lost the official 6-month test.** Over a single six-month window, a simple "same change as last year" rule can win.
* **The least trusted month is March 2027:** it is furthest ahead, has the widest range, and the data ends on an unusual month (17 hires in September 2026).
* **Unknown future events:** a freeze, a drive or a reorganisation must be entered as a scenario. Without one, the forecast assumes none.
* **Disclosed:** recency weighting was added after the holdout had been seen. Its half-life was chosen on the 25 earlier windows only.
* **Drift signs to watch:** actual headcount leaving the 80% range two months running; hires or exits far from the seasonal pattern; a new event type. Re-fit after each month's data (the forecast is trained through September 2026).

## Version & owner
* **Version:** `headcount-flow-1.0`, trained through 2026-09.
* **File:** `models/forecast_v1.json` (50 KB): the fitted terms, the backtests and the 84 forecast rows in the `sample_forecast` columns.
* **Owner:** Shamshad Ali · card written 20 Nov 2026.
