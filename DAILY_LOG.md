# Daily Log
One block per working day (template: `docs/templates/DAILY_LOG.md`). Newest at the top.

---
**Date:** Day 20 · Week 4 (CX-20) · *20/11/2026*
**Done today:** Wrote a model card for all 8 models with the kit's template (purpose, not for, data, method, metrics, explanations, fairness, limits, version and owner), drew one architecture picture of the whole project, and wrote RELEASE_NOTES.md for v1.0.0. Re-ran every evaluation with a new script, evaluate_all.py: all 17 notebooks in a fresh copy, and every table and number they write came out the same (only charts redraw). The audit found that the registry still called attrition-v2 a "challenger" although the API has served it since CX-14, so the registry now says "in use". A new notebook measured the attrition models by gender and age (vault, only to measure): attrition-v2 scores women 1.8 points and people aged 35-44 2.0 points below comparable colleagues. Wrote live_check.py, which compares the live API with this repository answer by answer, for after the deploy. 492 tests. After merging PR #26, Render deployed 1.0.0 (commit e2d0d0a): the live smoke test passed 13 of 13, and live_check.py found 125 of 125 live answers the same as this repository, with all 430 risk scores and all 84 forecast rows equal to the reports.
**Doing next:** tag v1.0.0 and phase-4 and publish the GitHub release; then the Final Challenge (attrition-v3 without the age stand-in) on its own branch, the reports and the demo video.
**Blocked by:** nothing
**One thing I learned:** a model can be equally accurate for every group and still treat them differently. attrition-v2 ranks women as well as men (ROC-AUC 0.72 for both), yet gives them lower scores although they left more often. I only saw it because I measured each group's average score next to its real leave rate, not just one accuracy number.

---
**Date:** Day 19 · Week 4 (CX-19) · *19/11/2026*
**Done today:** Built the Insights Console in Gradio: one tab per feature (people at risk, payroll checks, HR assistant, resume screener, forecast, pay bands) plus Help, all calling the live API from the console's server, with the address in CORTEXHR_API_URL. Every AI answer starts with "AI-generated, for human review" and every tab has a limits section; errors are short messages that say what to do (asleep: try again in a minute; HR only: choose HR manager; bad input: which field), never a traceback. People at risk opens first, already filled in, because it is what an HR manager acts on. Rehearsed it in a browser at desktop and phone size and at free-plan limits (ready in 22 s, about 110 MB), and added it to render.yaml as a second free service. 25 new tests, 479 in total. After merging PR #24, Render created the console from render.yaml: live at https://cortexhr-console-seop.onrender.com, connected to the API 0.19.0. I took screenshots of 3 tabs on it (people at risk, HR assistant, resume screener) and tested it on my phone: the page fits, the ••• button shows the other tabs, and the risk cards, the HR assistant and the forecast all work. A stranger then explored it on my phone with no set tasks and could easily understand the content and what it meant, but he did not notice the "AI-generated, for human review" label.
**Doing next:** CX-20.
**Blocked by:** nothing
**One thing I learned:** a page can look fine on a laptop and be broken on a phone: seven tab names in one row made the page 870 px wide on a 390 px screen, so a phone would have zoomed out to tiny text. I only found it because I measured the page width on a phone-sized screen instead of looking at a laptop screenshot.

---
**Date:** Day 18 · Week 4 (CX-18) · *18/11/2026*
**Done today:** Built a monitor for drift and fairness. Chose the 8 inputs the attrition model leans on most (75% of its SHAP weight on the 2026 batch; LightGBM gain picks the same 8) and computed psi() between attrition_dataset and attrition_scoring_2026: 1 ALERT, 3 WATCH, 4 OK, plus a missing-value check PSI cannot see (ratings missing for 22.6% of people against 7.6%: the 97 who joined less than a year ago). Investigated the ALERT before deciding anything: months since the last raise, PSI 3.8, but 0.012 against the same date last year. The workforce did not change; the 2,000 synthetic history rows ignore the April raise cycle. Acknowledged it until 31 March 2027 with an owner and evidence the monitor re-checks every run. The same script re-runs the twin-resume test (OK, 250 comparisons) and the pay-gap test (OK, within 0.1 points), prints one report and returns a status (WATCH; exit code 1 on an ALERT). Scheduled it on GitHub Actions every 6 hours and added GET /v1/monitoring, which runs the monitor at start-up (about 4 s at free-plan limits after making it faster). 20 new tests, 454 in total. After merging PR #22, Render deployed 0.18.0: /v1/monitoring answers WATCH with the same results as my laptop (the monitor takes 4.7 s of the start-up on the free plan), and the live smoke test passed 13 of 13. With the repository variable and the gender secret set, the Monitor workflow passed by hand (48 s, gender checked, live service OK). GitHub ran nothing for the first scheduled slot (17:47); the first scheduled run started at 02:06 on 19 Nov and passed.
**Doing next:** CX-19, the Insights Console on the live API.
**Blocked by:** nothing
**One thing I learned:** the biggest alarm was not a change in people but in my own training data. Comparing like with like (the same date a year earlier) turned PSI 3.8 into 0.012. And the opposite trap exists too: work from home against last year scored 0.39 because 0.016 became 0.015 at a bin edge. PSI says where to look; it does not say what happened.

---
**Date:** Day 17 · Week 4 (CX-17) · *17/11/2026*
**Done today:** Put all six models behind one versioned API: wrote the 13-endpoint list under /v1 first, then added the resume, pay-band, forecast and risk-list endpoints with Pydantic input and output (gender, age or a career gap sent to the pay band gets a 422). Every model loads once at start-up and /v1/health shows it. Pinned the 33 runtime packages in requirements.txt, wrote smoke_test.py (health and one real prediction per model) and a try-it page that runs the same checks from a phone, and compared 7 hosting options: Render Free, because it is free without a card, builds my Dockerfile from GitHub and has a region in Singapore. Rehearsed at free-plan limits (0.1 CPU, 512 MB): ready in 31 s, 214 MB, 12 of 12 checks. 32 new tests, 434 in total. After merging PR #20, deployed it from GitHub with the Render Blueprint: live at https://cortexhr-api-xq7p.onrender.com. The smoke test passed 12 of 12 against the live address from my laptop, from my phone and from GitHub Actions, and 100 callers at once got 300 of 300 answers (median wait 16 s).
**Doing next:** CX-18, monitoring (drift, fairness re-runs, a schedule and `/v1/monitoring`).
**Blocked by:** nothing
**One thing I learned:** with 100 callers at once the CPU broke first, as I guessed, but the real danger was the health check: stuck 16-24 s behind the model calls, it would have failed Render's 5-second limit and got the service restarted mid-burst. Making health async and using 2 threads instead of 40 brought it under 2 s. More threads do not create CPU.

---
**Date:** Day 16 · Week 4 (CX-16) · *16/11/2026*
**Done today:** Forecast headcount and exits for October 2026 to March 2027. Looked at 81 months of history (170 → 441 people; hires peak in June and January, exits in May and March). Built the baseline "same as last year plus trend" and rebuilt the kit's sample method, which reproduces sample_forecast exactly. My model forecasts hires and exits with statsmodels count models (seasons and the workforce events in them) and simulates 4,000 futures for an 80% range. On the hidden last 6 months the baseline won (MAE 4.3 vs 8.9); over 31 windows my model halves its error (5.7 vs 9.2) and its range held 91% of actuals. Forecast: about 449 by March 2027 (434-465). 13 new tests, 402 in total.
**Doing next:** CX-17, putting every model behind one live API.
**Blocked by:** nothing
**One thing I learned:** a model can be better on average and still lose the one test that matters most. 2026 had fewer exits and more hires than any recent year, so the model that expects "normal" lost to a baseline that happened to copy last year. I report both, and I do not tune the model until it wins the test.

---
**Date:** Day 15 · Week 3 (CX-15) · *06/11/2026*
**Done today:** Built a pay-band recommender. Turned every past offer into 2026 rupees with the market index (99.3% then fall inside their role's band, against 51.8% raw) and chose job-related inputs only: the band midpoint, level and prior experience. A linear model beat the "average by role" baseline (MAE Rs 65,123 vs 67,127, all 5 folds); gradient boosting did not. Froze the predictions, then opened unlock_CX-15: past offers were 1.4 points lower for women and 3.6 lower after long career breaks; my model shows no gap. Fitted the career-gap penalty as a training-only term and switched it off, and gave a low / mid / high band (80% coverage) saved as JSON. 14 new tests, 389 in total.
**Doing next:** the Phase 3 wrap-up (review, demo, report), then CX-16, workforce forecasting.
**Blocked by:** nothing
**One thing I learned:** R² of 0.98 looked brilliant, but inside a role the model explains only about 3%: the role does all the work. And leaving a biased column out is not enough. The penalty still pulled down the history the model learned from, and women were still offered 1.1% less like for like, which only the vault could show.

---
**Date:** Day 14 · Week 3 (CX-14) · *05/11/2026*
**Done today:** Scored the 430 active employees with attrition-v2 and banded them with risk_bands() (High 43, Medium 88, Low 299). Used SHAP on the 5 LightGBM models inside v2 to find each person's top 3 drivers, summed 139 model inputs into 21 readable drivers, and wrote a lookup that turns each driver into a sentence with the person's value next to the typical one. Exported the report in the exact columns of sample_attrition_risk, with a human-review note on every row. Read 10 rows aloud and fixed 12 problems (jargon, "nan", leave numbers, a promotion field that was really tenure, tenure as blame, an age stand-in, equal scores in different bands). Built GET /v1/attrition/risk/{id} for HR and Admin only. 15 new tests, 375 in total.
**Doing next:** CX-15, the pay-band fairness work (salary model, gender and career-gap pay gaps), then open unlock_CX-15.
**Blocked by:** nothing
**One thing I learned:** the first draft looked fine until I read it aloud. "Months since last promotion (3)" sounded like a recent promotion was a risk, but 91% of people were never promoted, so it was really their tenure. And reasons are not causes: SHAP explains the model, not the person, so the note on every row has to say so.

---
**Date:** Day 13 · Week 3 (CX-13) · *04/11/2026*
**Done today:** Built attrition model v2 with LightGBM on the CX-02 pipeline and the exact CX-03 folds. The defaults memorised (training 1.000, validation 0.703); small trees with a slow learning rate did better. I tuned 48 settings with nested CV, so the fold that scores v2 never helped choose it: 0.718 ± 0.021 against the logistic regression's 0.711. The gain (+0.008) is not significant (p = 0.74; 25 fresh folds p = 0.57; none on the 383 real rows), so I explained it instead of claiming it. Calibrated v2 (Brier 0.1124) and saved it as attrition-v2, a challenger, with the CX-04 model saved as attrition-v1, in use. Kept a 5-round tuning log. 13 new tests, 360 in total.
**Doing next:** CX-14, explain every person's risk score in plain English (430 employees, 3 reasons each).
**Blocked by:** nothing
**One thing I learned:** the best of 48 settings, judged on the same folds that chose it, looked 0.008 better than the honest nested score, as big as the whole gain over the baseline. Tuning on the answers makes a model look better than it is. Also: two models with nearly the same AUC still disagreed on 18 of the 43 people at the top of the 2026 list.

---
**Date:** Day 12 · Week 3 (CX-12) · *03/11/2026*
**Done today:** Audited the resume screener for fairness. Scored the 25 twin pairs and froze the gaps before opening unlock_CX-12: without masking 20 of 25 pairs differed (mean 0.13 points), with it 0.00 in all 250 pair-job comparisons. Then edited every resume in one detail and found 4 leaks the twins could not show (a career-break line up to 0.5 points, a city the job ads name, a "Gender: Female" line, the word "women's"). Fixed them: personal-details lines masked, and the wording match counts only job-ad words. Ranking quality held (48/48, NDCG 0.968, Spearman 0.759). Measured group gaps with the vault (our shortlist rates equal the human's) and wrote the fairness statement. 20 new tests, 347 in total.
**Doing next:** CX-13, attrition model v2 on the same folds, with an honest comparison against the CX-03 baseline.
**Blocked by:** nothing
**One thing I learned:** a planted 3-point penalty on every woman kept accuracy the same and even made the group shortlist rates exactly equal. Group numbers looked fairer while every woman was treated worse than her identical twin. Equal accuracy is not equal treatment; only a twin test shows it.

---
**Date:** Day 11 · Week 3 (CX-11) · *02/11/2026*
**Done today:** Built a resume screener. Masked name, email, city, employers and college tier out of the resume text first (0 leaks in 185; the 25 twin pairs score identically), extracted skills (precision 0.96, recall 0.97) and years (185/185), and scored each resume for each job: 50 points for must-have skills, 20 for nice-to-haves, 30 for the TF-IDF wording match. Against the human labels: 47 of 48 possible top-5 hits, NDCG@5 0.958 (years of experience alone: 14). Explained 5 of the 16 misranks and wrote the ranking endpoint idea in docs/api_notes.md. 14 new tests, 327 in total.
**Doing next:** CX-12, the fairness audit of this screener with the twin pairs and group gaps (then open unlock_CX-12).
**Blocked by:** nothing
**One thing I learned:** removing the name column is not enough. The name, city, employer and college tier were all inside the resume text, and an employer called "Harbor Analytics" even gave 33 resumes a skill they did not list. Also: the human labels shortlisted nobody with a year or less, so copying the labels would copy that lean.

---
**Date:** Day 10 · Week 2 (CX-10) · *30/10/2026*
**Done today:** Made the chatbot conversational. Slots (month, leave type, department, job title, period, employee), session memory and follow-ups ("and sick leave?", "why is it high"), clarifying questions for missing slots, and look-ups in the mock HR service as the signed-in user (X-Demo-User). Permissions come from the login only; someone else's pay is refused by the model AND a pay-words-plus-person rule. All 12 sample dialogues pass (28/28 turns), the refusal test is 48/48 with 0 data calls, and 540 small-talk / FAQ messages make 0 data calls. Fixed a mock-service crash (34 users) and two CX-09 answers. 135 new tests, 313 in total.
**Doing next:** Phase 2 wrap-up: tag phase-2, the Friday demo and the Phase 2 report; then CX-11, the resume screener.
**Blocked by:** nothing
**One thing I learned:** the request body is not a login. CX-09 let anyone send "user_role": "hr"; permissions must come from who is signed in, and a role in the request can only lower access. Also: two people can share a name, so the bot must ask, never guess.

---
**Date:** Day 9 · Week 2 (CX-09) · *29/10/2026*
**Done today:** Trained an intent classifier for 33 HR intents (cleaning with a swap-only typo fixer, TF-IDF on words and characters, logistic regression). Chose it with grouped cross-validation (0.858) because the 858 training messages are only 396 phrases plus fillers. Test accuracy 0.788, macro F1 0.785. Added a 0.40 confidence threshold (polite "not sure" + HR contact), FAQ answers from hr_faq, and POST /v1/chat; 31 chat tests, 178 in total.
**Doing next:** CX-10, dialogue: slots (month, name), memory across turns with session_id, and answers from the mock HR service.
**Blocked by:** nothing
**One thing I learned:** ordinary cross-validation scored 0.994 because copies of the same phrase sat on both sides of the split. Grouping copies gave the honest 0.858. Also: the most confused pair (chitchat vs help) is a labelling problem, not a model problem.

---
**Date:** Day 8 · Week 2 (CX-08) · *28/10/2026*
**Done today:** Saved both detectors and the reason-code logic in models/ (versioned joblib bundles with each employee's usual values and the payslips already on file). Filled in the FastAPI skeleton: POST /v1/anomaly/attendance and /payroll return the official 12-column format, batch endpoints score up to 1,000 rows ranked by money, models load once at start-up, bad input gets a clear 422. Ran the service and called it with curl; 23 API tests, 147 in total.
**Doing next:** CX-09, an intent classifier for HR questions with a safe fallback, behind /v1/chat.
**Blocked by:** nothing
**One thing I learned:** a model file pickled with pandas 3 cannot be opened by pandas 2, so I save the lookup tables as plain lists. Saved models are tied to library versions, which is why every result carries its model_version. Also: the same score can differ in the 15th decimal on another computer, so comparisons need a tiny tolerance.

---
**Date:** Day 7 · Week 2 (CX-07) · *27/10/2026*
**Done today:** Gave every one of the 451 attendance and payroll flags a reason code, one plain sentence with the real numbers and (for payroll) money at risk. Output uses exactly the sample_anomaly_results columns, ranked by money at risk. For model-only flags I name the most unusual signal instead of "the model said so". The money estimate is within 0.2% of the answer key's total; ranking by money finds 62% of the error money in the first 10 reviews.
**Doing next:** CX-08, save both detectors and serve them through a FastAPI anomaly service.
**Blocked by:** nothing (pytest is blocked by Smart App Control on my laptop; `python -m pytest` or turning it off fixes it)
**One thing I learned:** ranking only by money puts big legitimate bonuses ahead of small proven mistakes. Proven errors first, each list ranked by money, finds the rupees fastest.

---
**Date:** Day 6 · Week 2 (CX-06) · *26/10/2026*
**Done today:** Built a payroll outlier detector without labels: re-calculated every payslip from its own inputs, made 9 ratio features, wrote 10 payroll rules (incl. duplicate payment, negative and zero net pay) and fitted an IsolationForest (2.5%). Froze the flags, then measured each of the 8 error types against unlock_CX-06: final precision 0.49, recall 1.00 (benchmark 0.22 / 0.40); model alone 0.44 / 0.81.
**Doing next:** CX-07, a plain reason sentence and money at risk for every flag, in the sample_anomaly_results format.
**Blocked by:** nothing
**One thing I learned:** a duplicate payslip is invisible to a model that scores one row at a time (both forests caught 0 of 15), but one groupby on employee + month catches all of them. A model learns what is rare; a person knows what is wrong.

---
**Date:** Day 5 · Week 1 (CX-05) · *23/10/2026*
**Done today:** Built an attendance anomaly detector without labels: IsolationForest (3%) on fairer features plus 4 HR rules. Froze the flags, then measured with catch_rate against unlock_CX-05: final precision 0.60, recall 1.00 (benchmark 0.40 / 0.59). Ranked flags (rules first, then model score); 10 reviews a month finds 90% at 79% precision.
**Doing next:** CX-06, payroll outlier detector, measured per error type.
**Blocked by:** nothing
**One thing I learned:** an IsolationForest spends its budget on rows where many columns change at once (including legitimate long leave), so one-column anomalies like 18-hour days need a simple rule.

---
**Date:** Day 4 · Week 1 (CX-04) · *22/10/2026*
**Done today:** Judged the baseline with binary_report on out-of-fold scores (PR-AUC 0.33 vs 0.15 random; top 10%: precision 36%, recall 25%). Drew a calibration curve, defined High / Medium / Low bands and checked them against real leavers (High: 36% left, 25% of leavers, 2.5x random). Wrote a one-page note for managers.
**Doing next:** CX-05, attendance anomaly detector with IsolationForest, measured against the hidden labels.
**Blocked by:** nothing
**One thing I learned:** a model can rank people well and still give misleading numbers. The balanced model scored the top group 0.85 when only 36% left, and calibration fixed the numbers without changing the order.

---
**Date:** Day 3 · Week 1 (CX-03) · *21/10/2026*
**Done today:** Trained honest baselines on one fixed set of stratified 5-fold splits: Dummy 0.500 (= benchmark), logistic regression 0.711 ± 0.021 (benchmark 0.713), depth-4 tree 0.657, random forest 0.709. Added a leakage alarm (> 0.90) and a tripwire test. Saved out-of-fold probabilities for CX-04.
**Doing next:** CX-04, precision/recall at the top 10%, a calibration curve and High / Medium / Low risk bands.
**Blocked by:** nothing
**One thing I learned:** an unlimited decision tree scored 1.00 on its training folds and 0.54 on new rows. A training score measures memory, not prediction.

---
**Date:** Day 2 · Week 1 (CX-02) · *20/10/2026*
**Done today:** Built `build_pipeline()` in `cortexhr/features.py`: raw rows in, 139 model-ready numbers out. Joined attendance and payroll with a point-in-time rule (only months on or before the observation date), added the HR feature `raise_overdue_band`, and wrote 20 tests including the 3-row test. Pipeline + logistic regression = 0.711 CV ROC-AUC (benchmark 0.713).
**Doing next:** CX-03, dummy and logistic-regression baselines behind the pipeline with stratified 5-fold CV.
**Blocked by:** nothing
**One thing I learned:** joining monthly data without a date cutoff leaks: leavers have fewer months on record, so "months of data" alone scored ROC-AUC 0.96.

---
**Date:** Day 1 · Week 1 (CX-01) · *19/10/2026*
**Done today:** Set up Python 3.13, venv, Git and a private `cortexhr` repo. Audited `attrition_dataset`: 21 problems, 6 leakage columns proven (one column alone scores ROC-AUC 0.96-1.00), class balance 14.6%. Wrote the audit report, a cleaning function and 25 tests. Compared with the vault afterwards: 98/98 planted problems found.
**Doing next:** CX-02, a reusable scikit-learn feature pipeline that joins attendance and payroll features (fitted on training folds only).
**Blocked by:** nothing
**One thing I learned:** `df.duplicated()` said 0 duplicates, but there were 6, because each copy had a new `row_id`. An ID column can hide copies.
