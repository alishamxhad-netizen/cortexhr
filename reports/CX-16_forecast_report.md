# CX-16 · Forecast Headcount and Exits, with Uncertainty

| | |
|---|---|
| **Task** | CX-16, Week 4 Day 16 · Phase 4 Release: a tested 6-month forecast with ranges and a backtest |
| **Code** | [`cortexhr/forecast.py`](../cortexhr/forecast.py): event terms, the seasonal baseline, the kit method rebuilt, the hires-and-exits model, simulation, backtests, the sample format, save / load |
| **Notebook** | [`notebooks/16_forecast.ipynb`](../notebooks/16_forecast.ipynb) (about 30 seconds; no vault needed) |
| **Output** | [`cx16_forecast_2026-10_to_2027-03.csv`](cx16_forecast_2026-10_to_2027-03.csv) (84 rows, the `sample_forecast` columns) and [`models/forecast_v1.json`](../models/forecast_v1.json) (`headcount-flow-1.0`, for the API in CX-17) |
| **Tests** | [`tests/test_forecast.py`](../tests/test_forecast.py): 13 tests; whole suite **402 passed** |
| **Evidence** | [`cx16_backtest.md`](cx16_backtest.md) (backtest table) · [`figures/cx16_forecast.png`](figures/cx16_forecast.png) (forecast chart) · [`figures/cx16_backtest.png`](figures/cx16_backtest.png) · [`figures/cx16_history.png`](figures/cx16_history.png) · [`cx16_forecast.md`](cx16_forecast.md) · [`cx16_test_results.txt`](cx16_test_results.txt) |

**Result:**
* **The forecast:** about **449 people by March 2027 (80% range 434-465)**, up from 441, with about 42 hires and 34 exits over the six months.
* **The official test went to the baseline:** on the hidden last 6 months it missed by 4.3 people on average, my model by 8.9.
* **Over 31 windows, the model is clearly better:** 5.7 against 9.2, and its 80% range held 91% of actual headcounts.

| Checklist | Result |
|---|---|
| Backtest error is reported for baseline and model | **Official holdout** (fitted to March 2026, forecasting April-September 2026), MAE in people: baseline **4.3**, kit sample method 8.2, model **8.9**. **31 windows:** baseline 9.2, kit 18.9, model **5.7**. Exits: model 1.6 vs baseline 2.1 a month (section 4) |
| Interval is shown on a chart | `figures/cx16_forecast.png`: the 80% range from 4,000 simulated futures, for headcount and exits (section 5) |
| Events are handled | Freeze months left out of the hiring fit; hiring drives and pay / policy changes are model terms; a planned drive can be added as a scenario. Ignoring them: MAE 5.9 instead of 5.5 (section 3) |
| Output columns match the sample | The 10 `sample_forecast` columns, every sample row's metric, department and month present, plus company exits and hires: 84 rows (section 5) |

## 1. The history (`figures/cx16_history.png`)

**The data is consistent:**
* 81 months, January 2020 to September 2026, for the company and 11 departments.
* `headcount_end = headcount_start + hires - exits` holds in every company month, and the departments add up to the company total.

**Trend:**
* Headcount went from 170 to 441.
* Growth was fastest in 2022-23 (107 and 115 hires a year), slowed in 2024-25 and picked up in 2026.
* It is not a straight line.

**Seasons:**
* **Hires** have two peaks a year, June-July and January, and are quietest in April-May (about 5 a month).
* **Exits** peak in May, March and December (around the financial year end and the April appraisal) and are lowest in September-November.

**Unusual months** (more than 2 standard deviations from that calendar month's usual value):
* the COVID freeze: 0 hires from April to June 2020;
* hiring spikes in June 2022 (18), September 2023 (17) and February 2024 (17, during the Sales drive);
* exit spikes in March 2025 (9) and October 2025 (10);
* **September 2026, the last known month: 17 hires, with no event to explain it.**

**Attrition:** between 12% and 18% a year. 2026 so far is the lowest (12%), right after 2025 at 18%.

## 2. The baselines

* **Baseline, "same as last year plus trend":** forecast(t+k) = y(t) + [y(t+k−12) − y(t−12)]. That is today's headcount plus last year's change over the same months.
* **Exits baseline:** the same-month average of the last 3 years.
* **The kit's own method,** "linear trend (36m) + half-strength seasonality", rebuilt as `kit_sample_method()`.
  * It reproduces `sample_forecast` exactly, for the company and all 10 departments.
  * Its flaw is visible: the forecast starts on its trend line, so October 2026 is 426 while the last actual is 441.

## 3. The model, and how the events are handled

**The idea:** every month, headcount at the end = headcount at the start + hires − exits. So the model forecasts **the two flows**, with statsmodels count models, and adds them up.

| Part | What it is |
|---|---|
| Hires | Negative binomial; a seasonal shape (2 sine/cosine pairs of the month) + event terms; **no trend** |
| Exits | The same, as a **rate per person** (offset = log headcount at the start of the month); Poisson, because exits vary no more than chance |
| Recent months count more | Each month's weight halves every 36 months |
| The 80% range | 4,000 simulated futures. Each draws its own coefficients (model uncertainty) and its own monthly hires and exits (noise); the range is the 10th to 90th percentile |
| Departments | The same model on each department's own history and drives, then scaled so they add up to the company forecast (by at most 0.3%) |

**How the design was chosen:**
* All choices were made on **25 earlier 6-month windows**, whose forecasts end by March 2026.
* **A trend in hiring was rejected:** MAE 16.1, against 5.7 without one. Hiring peaked in 2022-23, and a fitted trend kept forecasting growth that did not come.
* **Two seasonal pairs beat three,** and forecasting the company directly beat adding up the departments (5.8 vs 6.3).
* The recency weighting came later (section 4).

| Event | Term | How it is handled | Estimated effect (company model) |
|---|---|---|---|
| EV-01 COVID hiring freeze (Apr-Jun 2020) | freeze | Hires: its 3 months (0 hires each) are left out of the hiring fit. As a term, its effect estimated as "infinite" and broke the simulation. Exits: a term | Exits ×0.63 (80%: 0.19-2.14) |
| EV-03, -05, -06, -07 hiring drives (Support, Engineering, Sales, Data & AI) | drive | A term in hires. For the company, any department's drive; for a department, its own drive. It matches `hiring_drive_flag` exactly | Hires ×1.19 in company drive months (80%: 0.93-1.54) |
| EV-02, -04, -08, -09 increment cut, hybrid policy, appraisal framework, bonus | pay_policy | A term in exits for the event month and the next one | Exits ×0.89 (80%: 0.64-1.25): **no clear effect**, said plainly |

**Why handling them matters:**
* **Ignoring the events makes forecasts worse:** on the 25 earlier windows, MAE rises from 5.45 to 5.91 people.
* **The drives would pass for seasons:** the 2024 and 2025 January drives would raise "normal" January hiring from 8.0 to 8.5.
* **Future events:** none is known for October 2026 to March 2027, so the terms are 0 there. `simulate(..., future_events={"drive": [...]})` gives "what if": a January-February 2027 drive would add about 3 people by March.

## 4. The backtest table (evidence: [`cx16_backtest.md`](cx16_backtest.md), [chart](figures/cx16_backtest.png))

**The official test:** hide the last 6 known months, fit on months up to March 2026, forecast April-September 2026.

| Month | Actual | Baseline | Kit sample method | Model | Model 80% range | Inside |
|---|---|---|---|---|---|---|
| Apr 2026 | 407 | 411 | 419.2 | 406.6 | 401-412 | yes |
| May 2026 | 409 | 412 | 420.5 | 405.9 | 398-415 | yes |
| Jun 2026 | 417 | 417 | 424.5 | 407.9 | 397-419 | yes |
| Jul 2026 | 421 | 420 | 429.6 | 412.5 | 399-426 | yes |
| Aug 2026 | 427 | 425 | 433.0 | 416.6 | 401-432 | yes |
| Sep 2026 | 441 | 425 | 437.6 | 418.8 | 403-435 | **no** |

| Test | Forecasts | Baseline MAE | Kit MAE | **Model MAE** | Model bias | Model inside 80% |
|---|---|---|---|---|---|---|
| **Official holdout** (Apr-Sep 2026), headcount | 6 | **4.33** | 8.21 | **8.93** | −8.93 | 5 of 6 |
| Official holdout, exits | 6 | 1.83 | | 1.92 | +1.79 | 6 of 6 |
| 25 earlier windows (design chosen here), headcount | 150 | 9.65 | 19.75 | **5.45** | −1.22 | 90% |
| 25 earlier windows, exits | 150 | 2.17 | | **1.60** | +0.07 | 85% |
| All 31 windows ending Mar 2024-Sep 2026, headcount | 186 | 9.19 | 18.88 | **5.69** | −2.26 | 91% |
| All 31 windows, exits | 186 | 2.07 | | **1.60** | +0.35 | 87% |

**What it means:**
* **The simple baseline won the official 6 months.** April-September 2026 was unlike the years before:
  * **fewer people left:** 25, where the model expected 36 (attrition fell to about 12% a year, from 18% in 2025);
  * **more joined:** 58, including 17 in September.
  * The model expects the average of recent years, so both surprises pushed the same way. The baseline copied 2025's April-September growth, which happened to be close.
* **Over many windows, the model is the better forecaster:**
  * it has the smaller error in 22 of 31 windows, and in the windows ending in 2026 (6.7 vs 7.3);
  * it is better at every horizon (1 month ahead: 2.9 vs 4.7; 6 months: 7.5 vs 13.3);
  * it beats the baseline in all 10 departments.
* **The baseline is erratic:** when last year had a growth spurt, it copies it, and it was 15-19 people out in late 2024.
* **The range is honest and slightly cautious:** 91% of actual headcounts fell inside the 80% range over 31 windows.

**What I changed after the official test:**
* I looked for the cause and let recent months count more (half-life 36 months), **choosing the half-life on the 25 earlier windows only**. There MAE went from 5.69 to 5.45 and the bias from −3.4 to −1.2 people.
* On the official window the change helps only a little: 9.67 → 8.93.
* That window has now been used to make a decision, so it can no longer judge this version fairly. I report it anyway.
* **Earlier disclosure:** when studying Phase 4 the day before, I ran four simple methods on the last 6 months. The model's design was chosen on the earlier windows.

## 5. The forecast (evidence: [`figures/cx16_forecast.png`](figures/cx16_forecast.png), [`cx16_forecast.md`](cx16_forecast.md))

| Month | Headcount | 80% range | Exits (80%) | Attrition % a month (80%) | Hires (80%) |
|---|---|---|---|---|---|
| Oct 2026 | 442.8 | 438-448 | 4.8 (2-8) | 1.10 (0.45-1.81) | 6.6 (2-12) |
| Nov 2026 | 443.8 | 436-452 | 5.4 (2-9) | 1.22 (0.45-2.03) | 6.5 (2-11) |
| Dec 2026 | 445.8 | 435-457 | 5.7 (3-9) | 1.29 (0.66-2.05) | 7.7 (3-13) |
| Jan 2027 | 448.2 | 436-461 | 5.8 (3-9) | 1.31 (0.66-2.05) | 8.3 (3-14) |
| Feb 2027 | 449.7 | 436-464 | 5.9 (3-9) | 1.31 (0.65-2.06) | 7.3 (3-12) |
| Mar 2027 | 449.2 | **434-465** | 6.5 (3-10) | 1.45 (0.67-2.27) | 6.0 (2-11) |

![Forecast from Sep 2026: about 449 people by March 2027](figures/cx16_forecast.png)

**How it compares:**
* **It grows more slowly than the last 12 months** (+47). The model expects the hiring level and exit rate of recent years, not 2026's unusual mix. If 2026 continues, actuals will land in the **upper half** of the range.
* **Inside the range:** the baseline (455 by March) and the drive scenario (452).
* **The kit method (440)** starts 15 people below today.

**The output file:**
* The 10 `sample_forecast` columns.
* Rows FC-0001 to FC-0066: company and department headcount, as in the sample.
* Then company exits, attrition rate and hires.
* `model_version` is `headcount-flow-1.0`, `trained_through` is `2026-09`.

## 6. Think for yourself: which month would I trust least? Why?

**March 2027, the last month,** for four reasons:
1. **Furthest ahead.** Uncertainty adds up month after month: the range is 10 people wide in October and 31 in March.
2. **The exit peak.** March is the financial year end, and exits have reached 9 in a March.
3. **Hiring-drive season.** January-March is when drives have happened (2024, 2025). None is planned, so none is assumed; one would add about 3 people, and a long one like 2025's much more.
4. **The model's known weakness shows most there.** The official backtest found it slow to notice a change, such as 2026's lower attrition, and that error grows each month the change goes unnoticed.

**Within March, the smallest departments** (Legal 11, Marketing 13) are the least certain: one hire or exit moves them 8-9%.

**What I would tell a planner:** plan on about 449, treat 434-465 as the realistic span, and re-run the forecast every month (it re-fits in about 2 seconds).

## 7. Limits

1. **81 months, including the 2020 COVID freeze.** Each season is estimated from only 7 Januaries, 7 Junes and so on.
2. **No events assumed ahead.** A freeze, drive or pay change is only known once announced; `future_events` covers a planned one.
3. **It expects the recent average,** so a real change (2026's lower attrition) shows up only gradually.
4. **The 80% range is slightly cautious:** 91% inside over 31 windows. It includes uncertainty about the model itself.
5. **Transfers between departments are not modelled** (14 in 81 months). Departments are scaled to the company total instead.
6. **It forecasts how many leave, not who.** The attrition model (CX-13 / CX-14) answers who.
7. **A real forecast would add more inputs:** the hiring plan, open requisitions and resignations already in their notice period, all known before the month starts.
8. **The chat still answers forecast questions from `sample_forecast`.** Connecting it to this forecast belongs with the unified API (CX-17).

## 8. Tests (evidence: [`cx16_test_results.txt`](cx16_test_results.txt))

| Tests | What they prove |
|---|---|
| `test_history_adds_up`, `test_event_terms_match_the_data` | The headcount identity and department totals; drive terms equal `hiring_drive_flag` for the company and all 10 departments; freeze and pay/policy months |
| `test_freeze_months_are_left_out_of_the_hiring_fit`, `test_recent_months_count_more` | No "infinite" freeze effect; the 36-month half-life |
| `test_baseline_is_same_as_last_year_plus_trend`, `test_kit_method_reproduces_sample_forecast` | The baseline on a hand-checked month (411); the kit method equals the sample for all 11 series |
| `test_fit_never_sees_months_after_the_origin`, `test_simulated_paths_follow_the_headcount_identity`, `test_same_seed_same_forecast_and_a_drive_adds_hires` | No look-ahead (changing later months changes nothing); every simulated path obeys end = start + hires − exits; reproducible; a scenario drive only moves its months |
| `test_output_columns_match_the_sample`, `test_departments_add_up_to_the_company` | The checklist format; every sample row has a twin; lower ≤ value ≤ upper; departments + Executive Office = company |
| `test_model_beats_both_baselines_on_the_earlier_windows`, `test_saved_evidence_is_current` | Model MAE under 70% of the baseline's on the 25 windows; range coverage 75-97%; the CSV, JSON and official holdout numbers are current |

**Library versions:**
* **Whole suite: 402 passed.**
* **On pandas 2.2 / scikit-learn 1.7 / statsmodels 0.14.5:** 400 passed, 2 skipped (by design). The notebook runs there; the company forecast and the official holdout are identical, and a few department values differ by 0.1.

## 9. Be ready to explain

| Question | Answer in one breath |
|---|---|
| Why forecast hires and exits instead of headcount? | Headcount is just start + hires − exits. The flows have clear seasons, and the simulation keeps every possible future consistent. |
| Why no trend? | Hiring peaked in 2022-23. A fitted trend kept forecasting growth that did not come: MAE 16 against 6. |
| Your model lost the official backtest. Why trust it? | One window is one draw. Over 31 windows it halves the baseline's error, and its range held 91% of actuals. It lost the one window where 2026 broke the pattern, and I report that. |
| What is the 80% range? | In 4,000 simulated futures, 80% end inside it. It covers both model uncertainty and month-to-month luck. |
| How are events handled? | Freeze months are left out of the hiring fit; drives and pay changes are model terms; a planned drive can be added as a scenario. |
| Which month do you trust least? | March 2027: furthest out, the exit peak, drive season, and where the model's slowness to notice change shows most. |
