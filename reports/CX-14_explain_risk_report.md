# CX-14 · Explain Every Person's Risk

| | |
|---|---|
| **Task** | CX-14, Week 3 Day 14 · Phase 3 Advanced depth: explain every person's attrition risk |
| **Code** | [`cortexhr/explain.py`](../cortexhr/explain.py): SHAP per person, 21 readable drivers, the sentence lookup, the report in the sample format · API `GET /v1/attrition/risk/{employee_id}` in [`api_skeleton/app/main.py`](../api_skeleton/app/main.py) |
| **Notebook** | [`notebooks/14_explain_risk.ipynb`](../notebooks/14_explain_risk.ipynb) (about 20 seconds) |
| **Output** | [`cx14_attrition_risk_2026.csv`](cx14_attrition_risk_2026.csv): **430 rows**, the 11 columns of `sample_attrition_risk` |
| **Tests** | [`tests/test_explain.py`](../tests/test_explain.py): 15 tests; whole suite **375 passed** |
| **Evidence** | [`cx14_sample_10_rows.md`](cx14_sample_10_rows.md) (sample of 10 rows) · [`figures/cx14_shap_summary.png`](figures/cx14_shap_summary.png) (SHAP summary chart) · [`cx14_read_aloud.md`](cx14_read_aloud.md) (10 rows read aloud: problems and fixes) · [`cx14_drivers.md`](cx14_drivers.md) (drivers, drift, v1 vs v2) · [`cx14_test_results.txt`](cx14_test_results.txt) |

**Result:**
* **Every one of the 430 active employees** has a score from `attrition-v2`, a band from `risk_bands()` (High 43, Medium 88, Low 299) and the 3 drivers that raised their score, in plain English.
* **The format** matches `sample_attrition_risk` column for column, and every row says it needs human review.
* **HR and Admin** can fetch one person's row from the API.

| Checklist | Result |
|---|---|
| 430 rows with score, band and 3 reasons | **430 rows**, all with score, band and 3 reason columns. For 9 of the lowest-risk people, fewer than 3 drivers raise the score noticeably, so the empty slot says *"No other factor raises this score noticeably"* instead of inventing a reason |
| Reasons are plain English | the person's value next to the typical one; no column names, *"nan"* or underscores (tested on all 1,290 reasons); 12 wording problems found by reading rows aloud and fixed (section 5) |
| Output format matches the sample | same 11 columns in the same order, same 430 employees in the same order, the same prediction ids, the same bands rule (`check_format()`: all `True`) |
| Each output says it needs human review | `model_note` on every row: *"Needs human review: a support signal for HR, never a decision on its own. The reasons are what raised this score in the model, not proof of why anyone would leave. …"*. The API returns it too |

**About the model:** CX-13 kept `attrition-v1` in use and `attrition-v2` as a challenger. This task asks for v2, so the report is v2's, and `model_version` says so on every row. v1 puts 76% of people in the same band (section 7). The shipping decision stays as it was.

## 1. Score and band

* **Scores:** P(leave within 12 months) from the calibrated v2. They run from 0.021 to 0.452 (median 0.098, average 0.115), against a 14.6% leave rate in training.
* **Bands:** `risk_bands()` (High = top 10%, Medium = next 20%) is applied to the score **as shown** (3 decimals), so people with the same score always share a band. Banding the unrounded scores had put two people who both show 0.140 into different bands (section 5).
* **Ties:** three people tie at the Medium cut-off (0.140), so Medium has 88 people instead of 86.
* **The bands are relative:** the High band averages 0.28, so most High people will **not** leave. The note says the bands are relative to the employees scored together.

## 2. SHAP: the drivers behind each score

**SHAP in plain words:** start from the average score. For one person, SHAP splits the difference between their score and the average into one share per input. *"Engagement pushed this score up by 0.6; pay pushed it down by 0.1."* The shares add up exactly to the person's score (in log-odds, the scale the model adds on).

* **v2 is a calibrated ensemble of 5 LightGBM models.** `TreeExplainer` (exact for trees) runs on each, and the 5 are averaged. For every model, the SHAP values plus its base value equal its raw score exactly (tested).
* **139 inputs become 21 drivers.** A model input is not a reason: department is 10 one-hot columns, and "raise overdue" is two columns. So the inputs are summed into 21 drivers, and a sum of SHAP values stays exact.
* **Each driver has a kind**, which decides its wording:
  * **act:** the company can look at it, such as engagement, pay, raises, manager changes, work-from-home days, bonus, workload, training or the performance review;
  * **context:** a pattern, not about the person, such as tenure, commute, role, location, contract, education or department turnover;
  * **sensitive:** attendance and leave, which can reflect health or family, and overall experience, which stands in for age.

![SHAP summary](figures/cx14_shap_summary.png)

**Reading the chart:** each dot is one person, right of the line raises the score, and colour is the person's own value (red = high, blue = low).
* **Engagement** is by far the strongest driver: a low survey score adds up to +0.6.
* **Manager changes** raise the score whenever there was one.
* **Being new** raises it; long tenure lowers it.
* **Pay raises** mostly *lower* scores in 2026, because almost everyone had a raise within the year.
* **A long commute** raises it, strongly for a few people (up to +0.9).

| Driver | Kind | Average \|SHAP\| | A reason for | Of the 43 High |
|---|---|---|---|---|
| Engagement survey score | act | 0.322 | 242 people | 34 |
| Pay raises | act | 0.179 | (lowers most scores) | |
| Manager changes | act | 0.152 | 120 | 32 |
| New to the company or position | context | 0.152 | 152 | 0 |
| Work-from-home days | act | 0.134 | 141 | 22 |
| Pay against the role midpoint | act | 0.090 | 89 | 8 |
| Last performance review | act | 0.076 | 51 | 15 |
| Bonus in the last 6 months | act | 0.072 | 134 | 10 |
| Attendance and leave | sensitive | 0.044 | 99 | 1 |
| Overall experience | sensitive | 0.009 | 49 | 0 |

The full table for all 21 drivers is in [`cx14_drivers.md`](cx14_drivers.md).

## 3. The lookup: from driver to sentence

`explain.sentence()` writes one sentence per driver, following six rules:
1. **The person's own value next to the typical one** (the median of the 430): *"Engagement survey score was 1.8 out of 5 (typical 3.6)"*.
2. **A typical value is never presented as unusual:** *"(close to the typical 3.6)"*.
3. **Point to what the company can check, never blame:** *"Joined 8 months ago: the first two years are when people leave most often in past data, so check onboarding and manager support"*.
4. **Context drivers say they are patterns:** *"More people left the Chennai office in past data: a pattern about the location"*.
5. **Sensitive drivers carry no numbers and a care note:** *"Attendance or leave changed recently: details stay private; ask with care, there can be health or family reasons"*.
6. **A weak driver** (under 0.05 log-odds) starts with *"Small effect:"*. If it is also close to typical, it is skipped.

The sentence picks the input that matters inside its driver. For example, the raise driver talks about the size of the last raise when that dominates, and says *"No pay raise for N months"* when the timing does.

## 4. The report (evidence: [sample of 10 rows](cx14_sample_10_rows.md))

The 10 rows were chosen by a rule (4 High, 3 Medium, 3 Low, evenly spaced through each band), not picked by hand:

| Row | Employee | Score | Band | Reason 1 | Reason 2 | Reason 3 |
|---|---|---|---|---|---|---|
| AR-0298 | EMP-0599 | 0.452 | High | Engagement survey score was 1.8 out of 5 (typical 3.6) | Last performance rating was 2 of 5 (typical 3): check that goals and support are clear | Works onsite, so few work-from-home days: 2% of days in the last 3 months (typical 38%) |
| AR-0338 | EMP-0646 | 0.292 | High | Engagement survey score was 2.3 out of 5 (typical 3.6) | 1 manager change in the last 12 months (typical 0) | Works onsite, so few work-from-home days: 2% of days in the last 3 months (typical 38%) |
| AR-0118 | EMP-0285 | 0.242 | High | Engagement survey score was 2.3 out of 5 (typical 3.6) | Paid 38% below the midpoint of the pay band for the role (typical 1% below) | 1 manager change in the last 12 months (typical 0) |
| AR-0261 | EMP-0547 | 0.205 | High | Paid 24% below the midpoint of the pay band for the role (typical 1% below) | 1 manager change in the last 12 months (typical 0) | Engagement survey score was 3.3 out of 5 (typical 3.6) |
| AR-0278 | EMP-0574 | 0.204 | Medium | 1 manager change in the last 12 months (typical 0) | Engagement survey score was 2.9 out of 5 (typical 3.6) | Attendance or leave changed recently: details stay private; ask with care, there can be health or family reasons |
| AR-0385 | EMP-0700 | 0.164 | Medium | 1 manager change in the last 12 months (typical 0) | No engagement survey answer on record (answering is voluntary) | Bonus in the last 6 months was 0% of fixed pay (typical 4%) |
| AR-0371 | EMP-0685 | 0.140 | Medium | On a fixed-term contract: more people on this contract type left in past data | Bonus in the last 6 months was 0% of fixed pay (typical 4%) | Engagement survey score was 3.6 out of 5 (close to the typical 3.6) |
| AR-0386 | EMP-0701 | 0.138 | Low | Bonus in the last 6 months was 0% of fixed pay (typical 4%) | No engagement survey answer on record (answering is voluntary) | Attendance or leave changed recently: details stay private; ask with care, there can be health or family reasons |
| AR-0007 | EMP-0019 | 0.074 | Low | Paid 20% below the midpoint of the pay band for the role (typical 1% below) | Engagement survey score was 3.3 out of 5 (typical 3.6) | Small effect: Career stage (years of experience): a pattern in past data, never a reason to treat anyone differently |
| AR-0130 | EMP-0307 | 0.021 | Low | Small effect: More people left the Bengaluru office in past data: a pattern about the location | No other factor raises this score noticeably | No other factor raises this score noticeably |

**Every row also carries:**
* `model_version` = `attrition-v2`;
* `model_note`: *"Needs human review: a support signal for HR, never a decision on its own. The reasons are what raised this score in the model, not proof of why anyone would leave. Bands: High = top 10%, Medium = next 20% of the employees scored together."*

**Compared with the kit's sample:** for the same people, the sample says *"Total experience years (31.8)"* and *"Wfh share 3m (0.9)"*. Those are column names with no units, no comparison, and the first is an age stand-in.

## 5. Reading 10 rows aloud (evidence: [`cx14_read_aloud.md`](cx14_read_aloud.md))

I wrote a **first draft** the way the kit sample does: the 3 biggest model inputs as *"Column name (value)"*. I read the 10 rows aloud and fixed what was confusing or unfair. Every example below is a real row:

| Problem heard | Example | First draft | Final wording |
|---|---|---|---|
| Model jargon and raw fractions | AR-0118 | Comp ratio (0.62) | Paid 38% below the midpoint of the pay band for the role (typical 1% below) |
| A number with no comparison | AR-0338 | Manager changes 12m (1) | 1 manager change in the last 12 months (typical 0) |
| Missing value shown as *nan* | AR-0385 | Last engagement score (nan) | No engagement survey answer on record (answering is voluntary) |
| Sensitive numbers on a list a manager may see | AR-0278 | Hist lop days 3m (1.50) | Attendance or leave changed recently: details stay private; ask with care, there can be health or family reasons |
| "Months since promotion" for someone never promoted: it is really tenure (true for 91% of the 430) | AR-0237 | Months since last promotion (31.00) | With the company for 2.6 years: people with less time here left more often in past data, so check support and growth |
| Tenure as if it were the person's fault | AR-0155 | Tenure months (46.00) | Small effect: With the company for 3.8 years: people with less time here left more often in past data, so check support and growth |
| A one-hot column instead of a reason | AR-0011 | Work mode onsite (1) | Works onsite, so few work-from-home days: 6% of days in the last 3 months (typical 38%) |
| Experience stands in for age | AR-0007 | Total experience years (15.80) | Small effect: Career stage (years of experience): a pattern in past data, never a reason to treat anyone differently |
| A weak driver read out like a strong one | AR-0028 | Training hours 12m (11.40) | Small effect: Training in the last 12 months: 11 hours (typical 21) |

**Three more problems only showed up once the final rows were read aloud:**
* **AR-0290 and AR-0215 both showed 0.140, but one was Medium and one Low.** *Fix:* band on the score as shown.
* **A typical value read as a reason.** One row's third reason was *"Paid 1% above the midpoint … (close to the typical 1% below)"*. *Fix:* a weak driver that is close to typical is skipped.
* **My first tenure sentence was wrong for some people.** It said *"Joined 37 months ago: the first two years are when people leave most often"*. *Fix:* the onboarding wording only below 24 months.

**Kept on purpose:** *"Works onsite, so few work-from-home days"* (141 people). It is a real driver the company can act on (flexibility). For roles that must be onsite, it is about the role, not the person.

**Checks on all 1,290 reasons** (and tests):
* no column names, underscores or *nan*;
* no *"short tenure"*, *"job hopper"*, *"old"* or *"age"*;
* sensitive drivers never quote a number;
* 217 *"Small effect:"* reasons;
* the longest reason is 137 characters.

## 6. Think for yourself: a reason mentions tenure. Could that be unfair to new joiners? How would I phrase it?

**Yes, it can be unfair:**
* A new joiner cannot change their tenure, so *"short tenure"* reads like a fault they cannot fix.
* It invites a self-fulfilling reaction: *"they will probably leave anyway, so why invest in them?"*
* It lumps together all 161 of the 430 who joined in the last two years.
* It stands in for other things: new joiners are more often young or early in their career.

**How I phrase it:**
* **Not:** *"Short tenure (8 months)"*
* **But:** *"Joined 8 months ago: the first two years are when people leave most often in past data, so check onboarding and manager support."*

**What this wording does:**
* **It states a fact, not a judgement.**
* **It says the pattern comes from past data about everyone who joined recently,** not from this person's plans.
* **It turns the reason into the company's job:** onboarding, a buddy, a manager check-in. The only right response to it is more support, never less investment.

**Where this is enforced:**
* After two years the wording changes (*"With the company for 3.2 years: people with less time here left more often in past data, so check support and growth"*), so the two-year claim is never made where it does not fit.
* A test checks that no reason ever says *"short tenure"*.

## 7. Limits of explanations

1. **Drivers, not causes.** SHAP shows how the *model* uses an input. *"No pay raise for 17 months"* means the model links it with leaving in past data, not that a raise would keep this person.
2. **Correlated inputs share credit.** Tenure and "months since promotion" are the same number for 91% of people, which is why they are one driver. Hours and overtime, or pay and raises, can still split credit between them.
3. **The 5 models inside v2 agree on the #1 input for only 63-80% of people.** Averaging them steadies the reasons, but a person's third reason is less certain than their first.
4. **Drift.** *Months since last raise* has shifted strongly from training to 2026: PSI 3.9, median 5 months against 9, because almost everyone had a recent raise. Tenure and work-from-home share are on watch. The explanations describe the model; they cannot say whether it still fits. That needs real outcomes (CX-18).
5. **Relative bands:** High means the top 10% of these 430, not a high chance of leaving.
6. **The reasons depend on the model:** v1 and v2 put 76% of people in the same band, and 25 of 43 High people are High in both.
7. **Sensitive inputs, and what I recommend:**
   * **Overall experience (an age stand-in):** holding it constant changes v2's ROC-AUC by +0.0006 (p = 0.71), so it adds no accuracy. **Drop it from the next model version.**
   * **The engagement score:** using it per person assumes the survey was not promised anonymous. If it was, it cannot be used.
   * **The report itself is sensitive:** in a real company it would be HR-only and never in git. Here it is fictional training data.

## 8. The API: `GET /v1/attrition/risk/{employee_id}`

* **At start-up** the API scores and explains the whole 2026 batch once (`explain.batch_report()`), because bands are relative to the batch.
* **Each call** returns that person's row in the sample format, including the human-review note.
* **Access:** only `X-Demo-User` ids with the HR or ADMIN role, because an individual risk score is sensitive. An employee gets **403**, no login **401**, an unknown id **404**.
* **`/v1/health`** shows the batch (model version, as-of date, 430 rows). `API_VERSION` is now 0.14.0.

## 9. Tests (evidence: [`cx14_test_results.txt`](cx14_test_results.txt))

| Tests | What they prove |
|---|---|
| `test_every_model_input_has_a_driver`, `test_shap_adds_up_exactly_and_drivers_keep_the_sum`, `test_reasons_only_use_drivers_that_raise_the_score` | all 139 inputs map to a driver; SHAP is exact for each of the 5 models; grouping keeps the sum; a driver that lowers the score is never a reason |
| `test_430_rows_in_the_sample_format`, `test_every_row_says_it_needs_human_review`, `test_bands_follow_the_rule_on_the_shown_score` | the checklist: 430 rows in the sample format, the note on every row, the bands rule with ties together |
| `test_reasons_are_plain_english`, `test_no_blaming_or_age_wording`, `test_sensitive_drivers_never_quote_a_number`, `test_a_typical_value_is_never_presented_as_unusual`, `test_tenure_wording_fits_the_person` | the read-aloud fixes, held on all 1,290 reasons |
| `test_the_exported_csv_is_the_current_report` | the CSV in `reports/` is what the code produces now |
| `test_api_gives_hr_the_explained_row`, `test_api_refuses_employees_and_strangers`, `test_health_shows_the_attrition_batch` | HR and Admin get the exact CSV row; employees get 403, strangers 401, unknown ids 404 |

* **Whole suite: 375 passed.**
* **On pandas 2.2 / scikit-learn 1.7 / LightGBM 4.3 / SHAP 0.46:** 373 passed and 2 skipped (by design). v2 is rebuilt on load there, and 99.8% of bands and every first reason are the same.
* **`requirements.txt` now says `shap>=0.46`:** SHAP 0.45 cannot run with NumPy 2.

## 10. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What is SHAP? | It splits one person's score into a share per input, starting from the average score, and the shares add up to the score exactly. A big positive share is a driver that raised it. |
| Why 21 drivers and not 139 inputs? | Department alone is 10 columns, and "raise overdue" is two. A reason must be one thing a person understands, and summing SHAP values keeps it exact. |
| Why do some reasons have no numbers? | Attendance and leave can reflect health or family, and experience stands in for age. The row says something changed and to ask with care; the details stay private. |
| Is a High person going to leave? | Probably not: High is the top 10% of this group and averages 0.28. It means "worth a conversation", and a person reviews every case. |
| Why are the reasons not causes? | SHAP explains the model, not the person. "No raise for 17 months" is what the model links with leaving in past data, not proof that a raise would keep them. |
| Who can see this? | HR and Admin only. The API refuses employees (403). In a real company the file would never be in git. |
