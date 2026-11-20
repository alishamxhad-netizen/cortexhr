# CortexHR 🧠

**The AI layer of Aura Workforce.** Most HR tools store records. CortexHR tells a company something is wrong *before* it costs money: attrition risk with reasons, payroll and attendance anomalies, an HR assistant, a fair resume screener and workforce forecasts, all built responsibly.

Built for **Zenith Nova Technologies** (a fictional client, 430 active employees). Leadership wants reasons and evidence, never a black-box score.

> ⚠️ **Fictional data only.** Every name, person and number in this repository is fictional training data. Never use real personal data.

**Release [v1.0.0](https://github.com/alishamxhad-netizen/cortexhr/releases/tag/v1.0.0) · 20 Nov 2026:** [release notes](RELEASE_NOTES.md) · [model cards](docs/model_cards/README.md) · [architecture](#architecture-v100) · [final audit](reports/CX-20_final_audit_report.md) · [final checklist](#final-submission-checklist)

## Live demo
| What | Link | Status |
|---|---|---|
| **CortexHR API**: all six models under `/v1` | **https://cortexhr-api-xq7p.onrender.com/v1/health** | ✅ live since 17 Nov 2026 (CX-17); **v1.0.0 since 20 Nov** ([live check](reports/cx20_live_check.txt): 125 of 125 answers equal this repository's). Render Free, Singapore. After 15 quiet minutes it sleeps, and the next visit takes about a minute |
| Try-it page (pick a role, get a pay band; run the smoke test from a phone) | **https://cortexhr-api-xq7p.onrender.com** | ✅ live (CX-17) |
| API documentation (every endpoint, *Try it out*) | **https://cortexhr-api-xq7p.onrender.com/docs** | ✅ live (CX-17) |
| Monitoring: the latest drift and fairness status | **https://cortexhr-api-xq7p.onrender.com/v1/monitoring** | CX-18 · live since 18 Nov ([answer](reports/cx18_monitoring_live.json)) |
| The scheduled monitor (every 6 hours) | [Actions → Monitor (drift and fairness)](https://github.com/alishamxhad-netizen/cortexhr/actions/workflows/monitor.yml) | CX-18 · first scheduled run 19 Nov ([screenshot](reports/figures/cx18_scheduled_run.png)) |
| **Insights Console**: one tab per feature, for people (no code) | **https://cortexhr-console-seop.onrender.com** | ✅ live since 19 Nov 2026 (CX-19), Render Free, Singapore; every answer comes from the live API ([screenshots](reports/figures/cx19_live_people.png)) |

## Progress

| Phase | Task | What | Status | Evidence |
|---|---|---|---|---|
| 1 · Build the base | **CX-01** | Data audit & leakage hunt | ✅ Done | [audit report](reports/CX-01_audit_report.md) · [notebook](notebooks/01_data_audit.ipynb) |
| | **CX-02** | Reusable feature pipeline | ✅ Done | [report](reports/CX-02_feature_pipeline_report.md) · [`features.py`](cortexhr/features.py) · [notebook](notebooks/02_feature_pipeline.ipynb) |
| | **CX-03** | Attrition baselines | ✅ Done | [report](reports/CX-03_baselines_report.md) · [comparison](reports/cx03_benchmark_comparison.md) · [notebook](notebooks/03_baselines.ipynb) |
| | **CX-04** | Honest evaluation & risk bands | ✅ Done | [report](reports/CX-04_evaluation_report.md) · [manager note](reports/CX-04_manager_note.md) · [notebook](notebooks/04_evaluation_risk_bands.ipynb) |
| | **CX-05** | Attendance anomaly detector | ✅ Done | [report](reports/CX-05_attendance_anomaly_report.md) · [metrics](reports/cx05_metrics.md) · [notebook](notebooks/05_attendance_anomalies.ipynb) |
| 2 · Core features | **CX-06** | Payroll outlier detector | ✅ Done | [report](reports/CX-06_payroll_anomaly_report.md) · [per-type metrics](reports/cx06_metrics.md) · [notebook](notebooks/06_payroll_anomalies.ipynb) |
| | **CX-07** | Reason codes & money at risk | ✅ Done | [report](reports/CX-07_reason_codes_report.md) · [top 20 flags](reports/cx07_top20.md) · [notebook](notebooks/07_reason_codes.ipynb) |
| | **CX-08** | Anomaly API (FastAPI) | ✅ Done | [report](reports/CX-08_anomaly_api_report.md) · [curl session](reports/cx08_curl_session.txt) · [`main.py`](api_skeleton/app/main.py) |
| | **CX-09** | HR chatbot: intents, FAQ answers, safe fallback | ✅ Done | [report](reports/CX-09_hr_chatbot_report.md) · [metrics](reports/cx09_metrics.md) · [conversations](reports/cx09_example_conversations.md) · [notebook](notebooks/09_hr_chatbot.ipynb) |
| | **CX-10** | Chatbot dialogue: slots, memory, permissions | ✅ Done | [report](reports/CX-10_dialogue_report.md) · [2 multi-turn chats](reports/cx10_multi_turn_chats.md) · [refusal test](reports/cx10_refusal_test.md) · [notebook](notebooks/10_dialogue.ipynb) |
| 3 · Advanced depth | **CX-11** | Resume ranking against job descriptions | ✅ Done | [report](reports/CX-11_resume_ranking_report.md) · [ranking quality](reports/cx11_ranking_quality.md) · [misranks](reports/cx11_misranks.md) · [notebook](notebooks/11_resume_ranking.ipynb) |
| | **CX-12** | Fairness audit of the resume screener | ✅ Done | [report](reports/CX-12_fairness_audit_report.md) · [before / after gaps](reports/cx12_before_after.md) · [fairness statement](reports/cx12_fairness_statement.md) · [notebook](notebooks/12_fairness_audit.ipynb) |
| | **CX-13** | Attrition model v2: beat the baseline honestly | ✅ Done | [report](reports/CX-13_attrition_v2_report.md) · [comparison table](reports/cx13_comparison.md) · [tuning log](reports/cx13_tuning_log.md) · [notebook](notebooks/13_attrition_v2.ipynb) |
| | **CX-14** | Explain every person's risk | ✅ Done | [report](reports/CX-14_explain_risk_report.md) · [430-row risk report](reports/cx14_attrition_risk_2026.csv) · [10 sample rows](reports/cx14_sample_10_rows.md) · [SHAP chart](reports/figures/cx14_shap_summary.png) · [notebook](notebooks/14_explain_risk.ipynb) |
| | **CX-15** | Recommend fair pay bands | ✅ Done | [report](reports/CX-15_pay_bands_report.md) · [metrics table](reports/cx15_metrics.md) · [gap table](reports/cx15_gap_table.md) · [gap chart](reports/figures/cx15_gaps.png) · [notebook](notebooks/15_pay_bands.ipynb) |
| 4 · Go-live | **CX-16** | Forecast headcount and exits, with uncertainty | ✅ Done | [report](reports/CX-16_forecast_report.md) · [backtest table](reports/cx16_backtest.md) · [forecast chart](reports/figures/cx16_forecast.png) · [notebook](notebooks/16_forecast.ipynb) |
| | **CX-17** | Release to production: one live CortexHR API | ✅ Done · [live](https://cortexhr-api-xq7p.onrender.com) | [report](reports/CX-17_live_api_report.md) · [live smoke test](reports/cx17_smoke_live.txt) · [live load test](reports/cx17_load_live.txt) · [100-caller load test write-up](reports/cx17_load_test.md) · [`main.py`](api_skeleton/app/main.py) · [`smoke_test.py`](smoke_test.py) |
| | **CX-18** | Watch the models: drift and fairness monitoring | ✅ Done · [live](https://cortexhr-api-xq7p.onrender.com/v1/monitoring) | [report](reports/CX-18_monitoring_report.md) · [PSI table](reports/cx18_psi_table.md) · [monitor output](reports/cx18_monitor_output.txt) · [live smoke test](reports/cx18_smoke_live.txt) · [scheduled run](reports/figures/cx18_scheduled_run.png) · [`monitor.py`](monitor.py) · [workflow](.github/workflows/monitor.yml) · [notebook](notebooks/18_monitoring.ipynb) |
| | **CX-19** | Build the Insights Console | ✅ Done · [live](https://cortexhr-console-seop.onrender.com) | [report](reports/CX-19_console_report.md) · [`console/`](console/app.py) · [live screenshots](reports/figures/cx19_live_people.png) · [free-plan rehearsal](reports/cx19_free_plan_check.txt) · [stranger and phone test](reports/cx19_stranger_test.md) |
| | **CX-20** | Model cards, final audit and handover | ✅ Done · [live 1.0.0](https://cortexhr-api-xq7p.onrender.com/v1/health) · demo to record | [report](reports/CX-20_final_audit_report.md) · [live check](reports/cx20_live_check.txt) · [live smoke test](reports/cx20_smoke_live.txt) · [model cards](docs/model_cards/README.md) · [release notes](RELEASE_NOTES.md) · [architecture](docs/architecture.png) · [evaluation re-run](reports/cx20_evaluation_rerun.md) · [attrition fairness](reports/cx20_attrition_fairness.md) · [notebook](notebooks/20_model_cards.ipynb) |

### CX-01 headline results
* **21 data problems** documented, including **6 leakage columns**, each proven: one column alone scores ROC-AUC 0.96-1.00, while the whole honest model scores about 0.71.
* **14.6%** of employees left, so an "always stays" model is 85.4% accurate and catches nobody.
* **98 / 98** planted problems found when checked against the answer key (afterwards), 0 false flags.
* `clean_attrition()` fixes everything with fixed, leakage-safe rules.

### CX-02 headline results
* `build_pipeline()` takes **raw rows in and returns 139 model-ready numbers**: guard → clean → point-in-time attendance & payroll history → HR features → impute / scale / one-hot.
* The history join uses only months **on or before** each observation date. Without that cutoff, "months on record" alone leaks the answer (CV ROC-AUC 0.96).
* New HR feature `raise_overdue_band`: people 18+ months past their last raise left at 32% vs 11% (training split).
* 3-row test passes. Pipeline + logistic regression = 0.711 CV ROC-AUC (benchmark 0.713).

### CX-03 headline results
| Model (stratified 5-fold, same folds) | ROC-AUC | Benchmark |
|---|---|---|
| Dummy (always stays) | 0.500 | 0.500 |
| **Logistic Regression (balanced)** | **0.711 ± 0.021** | 0.713 |
| Decision Tree (depth 4) | 0.657 ± 0.024 | 0.650 |
| Random Forest (300 trees) | 0.709 ± 0.022 | 0.715 |
| LEAKY LR (+ one exit column) | 1.000 → **leakage alarm** | 1.000 |

* An unlimited decision tree scores 1.00 on its training folds but 0.54 on validation folds: memorising is not predicting.
* A tripwire test fails if the baseline ever drifts out of the honest 0.68-0.74 band.

### CX-04 headline results
| Metric (out-of-fold) | Baseline | Random list |
|---|---|---|
| PR-AUC | **0.334** | 0.146 |
| Precision @ top 10% | **36%** | 15% |
| Recall @ top 10% | **25%** | 10% |

* **Risk bands:** High (top 10%) 36% left and holds 25% of all leavers (2.5x random). Medium 23%. Low 9%, but still 44% of leavers, so Low is not "safe".
* **Calibration:** the balanced model's raw scores are not probabilities (mean 0.39 vs 14.6% real). A calibrated version fixes the numbers (Brier 0.200 → 0.114) without changing the ranking.
* A [one-page note for managers](reports/CX-04_manager_note.md): the score supports a human decision and is never a decision.

### CX-05 headline results
| Attendance detector (measured with `catch_rate()` vs hidden labels) | Precision | Recall |
|---|---|---|
| Benchmark `anomaly_baselines` (IsolationForest 3%, raw columns) | 0.40 | 0.59 |
| IsolationForest 3% on my features | 0.56 | 0.82 |
| HR rules only | 0.94 | 0.81 |
| **Rules OR model (final)** | **0.60** | **1.00** |
| Final, top 10 flags per month | 0.79 | 0.90 |

* Built and frozen **without labels**; the vault was opened only to measure.
* Approved leave counts as explained, so the 35 maternity-style months are not flagged.
* The forest misses one-column anomalies (impossible hours, lateness) and rules miss sudden drops versus own history, so the two cover each other.

### CX-06 headline results
| Payroll detector (measured with `catch_rate()` vs hidden labels) | Precision | Recall |
|---|---|---|
| Benchmark `anomaly_baselines` (IsolationForest 2.5% on 6 columns) | 0.22 | 0.40 |
| IsolationForest 2.5% on my 9 ratios (model alone) | 0.44 | 0.81 |
| Payroll rules only (incl. re-calculating each payslip) | 1.00 | 1.00 |
| **Rules OR model (final)** | **0.49** | **1.00** |

* **All 8 error types caught**, each by its own reason code. [Per-type table](reports/cx06_metrics.md)
* More than 99% of payslips add up to the rupee, so re-calculating each payslip from its own inputs is the strongest check.
* **Hardest type: DOUBLE_PAYMENT.** Both forests caught 0 of 15, because a copy of a normal payslip looks normal. One rule (`employee + month` seen twice) catches all 15.
* The rules' 100% is a best case on synthetic data and was shaped by knowing the type list. The label-blind benchmark forest is the honest reference.

### CX-07 headline results
* **Every one of 451 flags explained**, in exactly the `sample_anomaly_results` columns and ranked by money at risk:
  * a reason code;
  * one plain sentence with the real numbers (*"Tax deducted (Rs 6,86,445) is more than gross pay (Rs 5,14,201), so take-home pay is minus Rs 1,74,244."*);
  * money at risk for payroll.
* Model-only flags no longer say "unusual combination". The sentence names what is unusual and what to check (*"A sales incentive of Rs 4,51,937 makes gross pay 2.6 times fixed pay; please confirm it was approved."*).
* Money at risk estimate vs the answer key: **Rs 2,14,75,737 vs Rs 2,15,21,684 (−0.2%)**.
* Ranking by money finds **62% of the real error money in the first 10 reviews** (48% by anomaly score).

### CX-08 headline results
* **Anomaly service:** `POST /v1/anomaly/attendance` and `POST /v1/anomaly/payroll` each return one row in the exact `sample_anomaly_results` format.
* **Batch:** batch versions take up to 1,000 rows (a whole payroll run of 418 payslips takes about 0.15 s).
* **Health:** `/v1/health` shows the model versions.
* **Models load once:** both detectors and the reason-code logic are saved in `models/` (versioned, about 0.6 MB each) and loaded **once** at start-up.
* **Validation:** bad input gets a clear 422 that names every problem. Real payroll mistakes (negative net, 10x gross) pass validation and get flagged.
* **Same answers as the audit:** all 451 CX-07 flags re-scored through the API give the identical reason, sentence and money.

### CX-09 headline results
| Intent classifier (TF-IDF words + characters, logistic regression) | Value |
|---|---|
| Grouped 5-fold CV on the training messages (used to choose) | 0.858 |
| **Test accuracy** (`chatbot_test_set`, 132 messages) | **0.788** |
| Test macro F1 | 0.785 |
| Answered with the 0.40 confidence threshold | 67%, of which 91% right |

* **Whole chatbot on the test set:** 62% right answers, 32% polite *"not sure, please contact HR"*, 6% wrong answers (none leaks or invents data).
* **FAQ answers** come word for word from `hr_faq`. `salary_of_other` is always refused, and HR-only intents are refused for employees.
* **Grouped CV matters:** the 858 messages are 396 phrases plus fillers. Ordinary CV says 0.994 because it tests on near-copies.
* **Most confused: chitchat vs help.** The labels contradict each other ("what can you do" = chitchat, "what can i ask you" = help).
* `POST /v1/chat` returns intent, reply, confidence and source.

### CX-10 headline results
| Checklist | Result |
|---|---|
| 12 sample dialogues behave correctly | **28 of 28 turns** right; **6 of 6 follow-ups** use the remembered topic and slots |
| Someone else's salary is always refused | **48 of 48** (12 phrasings × employee / HR / admin / not signed in), **0 data calls** |
| Missing slots trigger a clarifying question | **6 of 6** (month, department, job title, period) |
| Chit-chat never triggers a data call | **0 calls** over 540 small-talk and FAQ messages, each asked after a data question |

* **Slots and memory:** months (*"last month"*, *"mrach"*), leave types, departments, job titles, periods and names are remembered per conversation. *"and sick leave?"*, *"why is it high"* and *"show details"* are follow-ups.
* **Real answers:** the signed-in user's records come from the mock HR service (`X-Demo-User`); payroll flags and unusual attendance from the CX-08 detectors.
* **Permissions:** the role comes from the login, never from the message; a role in the request can only lower access. Records are always your own; HR gets aggregate views only.
* **Two people with the same name** (6 pairs in the data): HR is asked *"which one?"* with id, department and city; employees learn nothing.
* **Fixed on the way:**
  * the mock service crashed for 34 users (empty cells);
  * two CX-09 answers were wrong (CX-09 test numbers unchanged);
  * CX-09 trusted the role in the request body.
* **313 tests pass.**

### CX-11 headline results
| Checklist | Result |
|---|---|
| Ranking quality vs the human labels | **47 of 48** possible top-5 hits, **NDCG@5 0.958**, Spearman 0.767 (years of experience alone: 14 hits; random: 4) |
| 5 misranks explained | 16 of 555 labels on the wrong side of the shortlist line; 5 explained with a cause and a fix ([misranking table](reports/cx11_misranks.md)) |
| No name, gender, age or college tier in the score | masked out of the text first: **0 leaks** in 185 resumes; the **25 twin pairs score identically** for all 10 jobs |
| Explainable to a recruiter | *"82/100: 5 of 5 must-have skills = 50 points; 3 nice-to-have = 12; wording match = 20. Not scored: 4.8 years, meets the 3-year minimum."* |

* **The score:** 50 points for the job's must-have skills, 20 for nice-to-haves, 30 for the TF-IDF wording match of the masked resume. The weights were fixed before looking at the labels.
* **Years of experience are shown, not scored:** alone they rank badly, they stand in for age, and they penalise career breaks.
* **Biggest weakness:** resumes with no skills section are under-ranked, because a text reader only sees skills that are named.
* **Ranking endpoint idea:** `POST /v1/resumes/rank` in [docs/api_notes.md](docs/api_notes.md).
* **327 tests pass.**

### CX-12 headline results
| Checklist | Result |
|---|---|
| Average twin gap before and after | without masking: mean \|gap\| **0.13** points, 20 of 25 pairs differ → with it: **0.00** in all 250 pair-job comparisons |
| Ranking quality is still reported | top-5 hits 47 → **48 of 48**, NDCG@5 0.958 → **0.968**, Spearman 0.767 → 0.759 |
| Honest about what remains | [fairness statement](reports/cx12_fairness_statement.md): untested proxies, thin groups, a small like-for-like gap 185 resumes cannot rule out |
| Equal accuracy is not equal treatment | a planted 3-point penalty on every woman kept accuracy and made shortlist rates exactly equal, yet every woman scored below her identical twin |

* **4 more leaks found by editing every resume in one detail,** all invisible to the twin pairs: a career-break line (up to 0.5 points), a city the job ads name (0.4), a *Gender: Female* line and the word *women's* (0.1 each).
* **Fixed in `resume-rank-1.1`:** personal-details lines are masked, and the wording match counts only words used in the job ads (without their *Location* line).
* **Groups (vault, used only to measure):** our shortlist rates equal the human's for women (18.5%) and men (16.2%). Like for like, the gap is -1.05 points, inside what chance gives (p = 0.36), so it stays on the watch list.
* **347 tests pass.**

### CX-13 headline results
| Checklist | Result |
|---|---|
| Compared on the same folds | the CX-03 folds, row by row; the baselines reproduce their CX-03 scores to 4 decimals |
| Gain is real or the lack of it is explained | v2 (LightGBM, nested CV) **0.718 ± 0.021** vs logistic 0.711 ± 0.021: **+0.008, p = 0.74** (+0.007 on 25 fresh folds, p = 0.57; none on the 383 real rows). Not claimed; explained by 349 leavers, an almost additive pattern, and thin history features |
| Tuning log kept | [5 rounds](reports/cx13_tuning_log.md): the defaults memorise (training 1.000) → small trees → 48 settings with nested CV; the "best of grid" number is 0.008 too optimistic |
| Model is saved with a version | `attrition-v2` (calibrated LightGBM, **challenger**) and `attrition-v1` (CX-04 calibrated logistic, **in use**), both in `models/models_info.json` |

* **Calibrated:** v2's top tenth said 0.36 while 40% left; after sigmoid calibration it says 0.41 (best Brier, 0.1124).
* **Not shipped:** the gain is within noise, and the two versions' 2026 top-10% lists share only 25 of 43 names. v2 runs in shadow mode until real outcomes arrive.
* **360 tests pass.**

### CX-14 headline results
| Checklist | Result |
|---|---|
| 430 rows with score, band and 3 reasons | [`cx14_attrition_risk_2026.csv`](reports/cx14_attrition_risk_2026.csv): High 43, Medium 88, Low 299; 3 reasons each from SHAP (9 of the lowest-risk rows say *"No other factor raises this score noticeably"* rather than invent one) |
| Reasons are plain English | *"Engagement survey score was 1.8 out of 5 (typical 3.6)"*, *"Joined 8 months ago: the first two years are when people leave most often in past data, so check onboarding and manager support"*; 12 problems found by [reading rows aloud](reports/cx14_read_aloud.md) and fixed |
| Output format matches the sample | the 11 columns of `sample_attrition_risk`, same order, same 430 employees and ids (`explain.check_format()` all true) |
| Each output says it needs human review | `model_note` on every row, and in the API answer |

* **The reasons come from SHAP:** 5 LightGBM models, exact, averaged; 139 inputs summed into 21 drivers marked *act*, *context* or *sensitive*. Attendance, leave and experience are worded without numbers.
* **The API:** `GET /v1/attrition/risk/{employee_id}` serves one person's row, to HR and Admin only (an employee gets 403).
* **Limits:** reasons are drivers, not causes. Months since last raise has drifted strongly (PSI 3.9). The age stand-in `total_experience_years` adds no accuracy and should be dropped from the next model.
* **375 tests pass.**

### CX-15 headline results
| Checklist | Result |
|---|---|
| Compared with the simple baseline | "average by role" **Rs 67,127** MAE (R² 0.980) → shipped linear model **Rs 65,123** (R² 0.982), better in 5 of 5 folds (p = 0.06); gradient boosting Rs 66,534 at best. The real step is the market index: raw-rupee averages miss by Rs 1,83,025 |
| Group gaps measured and explained | [gap table](reports/cx15_gap_table.md): past offers were **1.38 points** lower for women and **3.60** lower after 13-36 months' career gap; the shipped model **+0.03** and **+0.04**. A model using the career gap copies the full 3.60 |
| Output is a range, not one number | low / mid / high = mid × 0.900 to × 1.106, inside the role's 2026 band (R002 with 4 years: Rs 4.6 / 5.1 / 5.65 lakh); 80% of comparable offers fall inside |
| Limits are written down | [report, section 7](reports/CX-15_pay_bands_report.md#7-limits): history-based, only known penalties removed, about 3% explained inside a role, thin groups |

* **Job-related inputs only:** the role's band, level and prior experience. Gender, career gap, location, education and skills count are never inputs, so the same job inputs get the same band whoever asks.
* **The career-gap penalty is neutralised, not just dropped:** fitted as a training-only term, then set to 0, so it cannot lower everyone's level. No accuracy lost.
* **Found with the vault:** women were still offered 1.14% less with level, experience and career gap held equal (p = 0.0002). Removing that too needs gender in training: recommended to HR and legal, not shipped.
* **Saved as JSON** (`models/pay_band_v1.json`, `pay-band-1.0`): identical on the oldest and newest library versions.
* **389 tests pass.**

### CX-16 headline results
| Checklist | Result |
|---|---|
| Backtest error is reported for baseline and model | **Official holdout** (last 6 known months hidden), MAE in people: baseline **4.3**, kit sample method 8.2, model **8.9**: the baseline won this window. **31 windows:** model **5.7**, baseline 9.2, kit 18.9; exits 1.6 vs 2.1 a month ([backtest table](reports/cx16_backtest.md)) |
| Interval is shown on a chart | [forecast chart](reports/figures/cx16_forecast.png): 80% range from 4,000 simulated futures; it held 91% of actuals over 31 windows |
| Events are handled | freeze months left out of the hiring fit; hiring drives and pay/policy changes are model terms; a planned drive can be added as a scenario. Ignoring them: MAE 5.9 instead of 5.5 |
| Output columns match the sample | the 10 `sample_forecast` columns; every sample row has a twin, plus company exits and hires: [84 rows](reports/cx16_forecast_2026-10_to_2027-03.csv) |

* **The forecast:** about **449 people by March 2027 (80% range 434-465)**, from 441, with about 42 hires and 34 exits.
* **The model forecasts hires and exits, not headcount.** Headcount = start + hires − exits; both flows are statsmodels count models with seasons and events, exits as a rate per person, recent months weighted more.
* **Honest about the holdout:** April-September 2026 had fewer exits and more hires than any recent year. The model, which expects the recent average, under-forecast by 9; the baseline happened to copy a similar 2025.
* **The kit's sample method, rebuilt, reproduces `sample_forecast` exactly** and shows why it starts 15 people below today (it extends a 36-month trend line).
* **Least trusted month: March 2027** (furthest out, exit peak, hiring-drive season).
* **402 tests pass.**

### CX-17 headline results
| Checklist | Result |
|---|---|
| `/v1/health` and every model endpoint work on the live address | ✅ **https://cortexhr-api-xq7p.onrender.com**: 13 endpoints for the six models ([list](#endpoints-v1)); `/v1/health` ok, version 0.17.0 built from commit `d5c082e`, each model loaded once |
| Smoke test passes against the live URL | ✅ `smoke_test.py`: health, one real prediction per model, 2 safety refusals and the try-it page = 12 checks. **Live: 12 of 12 in 6.8 s** from my laptop ([output](reports/cx17_smoke_live.txt)) and **12 of 12 in 3.5 s from my phone** ([screenshot](reports/figures/cx17_phone_smoke.jpg)); the GitHub Actions run passed too ([Smoke test (live API)](https://github.com/alishamxhad-netizen/cortexhr/actions/workflows/smoke-test.yml)); before deploying, 12 of 12 at free-plan limits ([output](reports/cx17_smoke_free_plan_local.txt)) |
| No secret is in the repository | none is needed (no database, no paid keys, no passwords); every setting is a plain environment variable; a test scans every tracked file for 8 kinds of key and password |
| Hosting choice and reason written down | **Render Free**, Docker, Singapore: [comparison table and why](#hosting-why-render-free) |

* **One API, six models, loaded once:** anomaly (attendance and payroll), chat, attrition risk, resume ranking, pay band and forecast. `/v1/health` shows `load_counts` = 1 for each, plus the live commit, memory and library versions.
* **Pydantic in and out on every endpoint.** Unknown fields are refused; sending gender, age or a career gap to the pay band is refused with a 422 that says it is never used.
* **Pinned:** `requirements.txt` holds the 33 runtime packages at the exact versions the tests ran with; notebooks and tests add `requirements-dev.txt`. The Docker image installs only the runtime list.
* **Rehearsed before deploying:** the image's files, a fresh Python 3.13 environment and the Render settings, in a container limited like the free plan (0.1 CPU, 512 MB, read-only, non-root): ready in **31 s**, **214 MB**, 12 of 12 checks.
* **100 callers at once** ([guess, then test](reports/cx17_load_test.md)): the CPU breaks first, as guessed. All 300 requests were answered with no errors, but the median caller waited about 22 s, and the health check queued for up to 24 s (Render allows 5). Fixed: health no longer waits for a worker thread, and 2 threads instead of 40 → health at most 1.9 s. **Live** ([output](reports/cx17_load_live.txt)): 300 of 300 answered in 50 s, median wait 16 s, health at most 3.4 s, memory 197 → 203 MB, still up after the burst.
* **The chat now answers from the real models:** risk from the CX-14 report, pay from the CX-15 recommender, headcount from the CX-16 forecast (before, the kit's samples).
* **A try-it page** at `/`: pick a role and experience, get a pay band, without the API docs. Its *Is everything working?* button runs the smoke checks from the phone.
* **434 tests pass.**

### CX-18 headline results
| Checklist | Result |
|---|---|
| PSI table with a verdict per feature | ✅ the 8 inputs the attrition model leans on most (75% of its weight on the 2026 batch): **1 ALERT, 3 WATCH, 4 OK** ([table](reports/cx18_psi_table.md), [chart](reports/figures/cx18_drift.png)), plus a missing-value WATCH that PSI cannot see: last performance rating missing for 22.6% of people, against 7.6% |
| Fairness checks re-run automatically | ✅ in every run: **twin resumes** (250 comparisons, largest gap 0 points) and **pay gaps** of the recommendation by career gap and gender (all within ±0.1 points of the band midpoint, against up to −3.8 in past offers): both OK. Each check is shown to fail on a planted problem |
| Schedule is running | ✅ GitHub Actions *Monitor (drift and fairness)*, every 6 hours ([workflow](.github/workflows/monitor.yml)): run #2, **started by the schedule** on 19 Nov, passed in 1 min 21 s ([screenshot](reports/figures/cx18_scheduled_run.png)); run #1, by hand, passed in 48 s with gender checked and the live service agreeing |
| Live endpoint returns the latest status | ✅ `GET /v1/monitoring` on the live service answers **WATCH**, with the same results and data fingerprints as the repository ([answer](reports/cx18_monitoring_live.json)); the service runs the monitor at start-up (4.7 s on the free plan) and the scheduled job checks it says the same. Live smoke test 13 of 13 ([output](reports/cx18_smoke_live.txt)) |

* **Status: WATCH.** Nothing is broken; tenure (0.21), work from home (0.11), pay against the midpoint (0.10) and the missing ratings are to keep an eye on.
* **The ALERT was investigated before anything else:** months since the last raise, PSI 3.8. Against the **same date last year** (30 Sep 2025, real rows) it is **0.012**. The workforce did not change: the 2,000 synthetic history rows in the training data ignore the April raise cycle. The ALERT is **acknowledged** until 31 March 2027, with an owner, a reason and the evidence that must stay true. It then counts as WATCH but stays in every report; when the date passes or the evidence fails, it is an ALERT again.
* **The 4-step plan for an ALERT:** 1. check the data, not the model (same date last year, missing values, units); 2. measure the effect on the predictions; 3. decide with the owner (fix the data, or retrain and compare on the same people); 4. write the decision down and let the next run confirm. [Details](#if-psi-shows-an-alert-the-4-step-plan).
* **One report, one status, three places:** `python monitor.py` (exit code 0 = OK or WATCH, 1 = ALERT), the schedule (report in the run summary, red on an ALERT, and GitHub sends a notification) and `GET /v1/monitoring` on the live service.
* **Gender never enters the repository or the live service.** The scheduled job can get it from an encrypted GitHub secret (only id and gender, about 10 KB); without it the gender rows say SKIPPED.
* **454 tests pass.**

### CX-19 headline results
| Checklist | Result |
|---|---|
| A stranger can use it without help | ✅ designed for it (a **Start here** first tab already filled in, one line per tab on what it is for, example buttons, plain words, a phone layout) and tried on 19 Nov: a stranger explored the live console on my phone, with no set tasks, and could easily understand it. He did not notice the review label, so it needs to stand out more ([sheet](reports/cx19_stranger_test.md)) |
| Every output carries the review label | ✅ "AI-generated, for human review" starts every AI answer on every tab (a test checks each one against the real API) |
| Errors show friendly messages | ✅ asleep, unreachable, refused, not found, invalid input, too large, failing or unexpected: a short message saying what to do, never a traceback (12 kinds tested; [screenshot](reports/figures/cx19_rehearsal_api_down.png)) |
| Console and API are both live | ✅ **https://cortexhr-console-seop.onrender.com**, created by Render from `render.yaml` on 19 Nov and connected to the live API 0.19.0 through `CORTEXHR_API_URL`. Screenshots of 3 tabs on the live console: [people at risk](reports/figures/cx19_live_people.png), [HR assistant](reports/figures/cx19_live_assistant.png), [resume screener](reports/figures/cx19_live_screener.png); [on a phone](reports/figures/cx19_live_phone.jpg) |

* **Gradio console, 7 tabs:** People at risk (opens first, filled in), Payroll checks, HR assistant, Resume screener, Forecast, Pay bands, Help. [Section](#insights-console-cx-19) · [report](reports/CX-19_console_report.md).
* **A thin client:** no model, no data; every answer from the API, called from the console's server. The tests check that it shows exactly the API's numbers (scores, rankings, forecast values).
* **At free-plan limits:** ready in 22 s, about 110 MB, every tab working, the page as wide as a phone screen ([check](reports/cx19_free_plan_check.txt)).
* **Which tab first?** People at risk: it is what an HR manager acts on, so the console opens there.
* **479 tests pass.**

### CX-20 headline results
| Checklist | Result |
|---|---|
| Every model has a model card | ✅ 8 cards in [`docs/model_cards/`](docs/model_cards/README.md), each with the template's 9 parts (a test checks every model the API serves) |
| Numbers match the live service | ✅ **125 of 125** live answers equal this repository's, and all 430 risk scores and 84 forecast rows equal the CX-14 and CX-16 reports ([live check](reports/cx20_live_check.txt), 20 Nov, live 1.0.0 at commit `e2d0d0a`). Live smoke test 13 of 13 ([output](reports/cx20_smoke_live.txt)) |
| Release notes written | ✅ [`RELEASE_NOTES.md`](RELEASE_NOTES.md): what is included, what is not, known limits; tag `v1.0.0` |
| Demo recorded and link tested | the 5-minute demo is recorded after the release |

* **Every evaluation re-run:** `evaluate_all.py` ran all 17 notebooks again. Every table and number they write came out the same; only charts redraw ([results](reports/cx20_evaluation_rerun.md)).
* **A new fairness finding:** `attrition-v2` scores women 1.8 points and people aged 35-44 2.0 points below comparable colleagues (p = 0.02 and 0.03), although their real leave rates are not lower ([table](reports/cx20_attrition_fairness.md)).
* **The registry fixed:** `attrition-v2` is now "in use" in `models_info.json` (it has served the risk list since CX-14).
* **The model I would not release yet:** attrition risk, for named people. The reasons are in [its card](docs/model_cards/attrition-v2.md#limits--risks).
* **Final Challenge:** `attrition-v3` without the age stand-in, on its own branch.
* **492 tests pass.**

## Tech stack
Python 3.13 · pandas · scikit-learn · LightGBM · SHAP · statsmodels · FastAPI · Pydantic · Gradio (the console) · Docker · Render · GitHub Actions · pytest

## Run it locally
1. Install **Python 3.11+** (tested on 3.13), **Git** and **VS Code**.
2. Clone and enter the repo:
   ```bash
   git clone https://github.com/alishamxhad-netizen/cortexhr.git
   cd cortexhr
   ```
3. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows (PowerShell):  .venv\Scripts\Activate.ps1
   # macOS / Linux:         source .venv/bin/activate
   ```
4. Install the libraries: `pip install -r requirements-dev.txt` (everything: the API's pinned `requirements.txt` plus what the notebooks and tests need; the API alone needs only `requirements.txt`)
5. Run the tests: `python -m pytest` (or `pytest`), which should print **479 passed** (about 2 minutes). If Windows 11 says *"An Application Control policy has blocked this file"*, Smart App Control is blocking the unsigned compiled parts of pandas / scikit-learn. Turn it off in **Windows Security → App & browser control → Smart App Control settings**, or run the project inside WSL.
6. Open the notebooks with `jupyter lab` and choose **Run ▸ Restart Kernel and Run All Cells**. Each takes about 15 seconds and writes its evidence to `reports/`:
   * `notebooks/01_data_audit.ipynb` (CX-01)
   * `notebooks/02_feature_pipeline.ipynb` (CX-02)
   * `notebooks/03_baselines.ipynb` (CX-03, about 1 minute)
   * `notebooks/04_evaluation_risk_bands.ipynb` (CX-04, about 30 seconds; also writes the manager note)
   * `notebooks/05_attendance_anomalies.ipynb` (CX-05, about 15 seconds; its measuring step needs the vault folder)
   * `notebooks/06_payroll_anomalies.ipynb` (CX-06, about 15 seconds; its measuring step needs the vault folder)
   * `notebooks/07_reason_codes.ipynb` (CX-07, about 15 seconds; its two answer-key checks need the vault folder)
   * `notebooks/09_hr_chatbot.ipynb` (CX-09, about 30 seconds; no vault needed)
   * `notebooks/10_dialogue.ipynb` (CX-10, about 30 seconds; runs the mock HR service in-process, no server needed)
   * `notebooks/11_resume_ranking.ipynb` (CX-11, about 15 seconds; no vault needed; pins the CX-11 version of the screener)
   * `notebooks/12_fairness_audit.ipynb` (CX-12, about 1 minute; needs the vault folder: copy `04_Validation_Vault` into the repo folder, it is git-ignored)
   * `notebooks/13_attrition_v2.ipynb` (CX-13, about 3 minutes; no vault needed; rewrites `models/attrition_v*.joblib` only if their settings or evaluation changed)
   * `notebooks/14_explain_risk.ipynb` (CX-14, about 20 seconds; no vault needed)
   * `notebooks/15_pay_bands.ipynb` (CX-15, about 15 seconds; its gap step needs the vault folder)
   * `notebooks/16_forecast.ipynb` (CX-16, about 30 seconds; no vault needed)
7. Use the pipeline in your own code:
   ```python
   from cortexhr.features import build_pipeline, load_training_data
   X, y = load_training_data()            # raw rows (duplicates removed) and the target
   pipe = build_pipeline().fit(X, y)      # fit on TRAINING rows only
   numbers = pipe.transform(X.head(3))    # model-ready DataFrame, 139 columns
   ```

## The CortexHR API (CX-17)
One process serves all six models. Since CX-17 the mock HR system runs inside the API, so **one terminal is enough** (the chatbot used to need a second server).

1. **Start it** from the repo folder and leave this terminal open:
   ```
   python -m uvicorn api_skeleton.app.main:app --port 8000
   ```
   It prints `CortexHR API 0.17.0 ready in …s` once all six models are loaded (about 2 seconds on a laptop).
2. **Try it:** http://127.0.0.1:8000 is the try-it page (pick a role, get a pay band); http://127.0.0.1:8000/docs lists every endpoint with a *Try it out* button.
3. **Smoke test** from a second terminal: `python smoke_test.py` (it calls http://127.0.0.1:8000 unless you give another address) should end with `12 of 12 checks passed`.
4. **Stop it** with **Ctrl+C**.

### Endpoints (`/v1`)
Every input and output is a Pydantic model: a wrong or unknown field gets a **422** that lists each problem in plain words. Every response carries an `X-Request-ID` header (also written in the server log) and `X-API-Version`.

| Method | Endpoint | Model | Who may call | Input | Returns |
|---|---|---|---|---|---|
| GET | `/v1/health` | all | anyone | | `status`, `api_version`, live commit, memory, `load_counts` (1 per model = loaded once), every model's version and training date, settings, limits |
| POST | `/v1/anomaly/attendance` | attendance detector `iforest-attendance-1.0` | anyone | one employee-month | one row in the official `sample_anomaly_results` format |
| POST | `/v1/anomaly/payroll` | payroll detector `iforest-payroll-1.0` | anyone | one payslip | one row in the official format, money at risk if flagged |
| POST | `/v1/anomaly/attendance/batch` | attendance detector | anyone | `{"rows": [...]}`, 1-1,000 rows, ids unique | flags ranked (`?include_unflagged=true` for all rows) |
| POST | `/v1/anomaly/payroll/batch` | payroll detector | anyone | `{"rows": [...]}`, 1-1,000 payslips | flags ranked by money at risk; a second payslip in the same batch is caught |
| POST | `/v1/chat` | chat intent `chat-intent-1.0` + dialogue, answering from the HR system and the models below | anyone; signed in for own records, HR / Admin for team answers | `{"message": "...", "session_id": "..."}` | `intent`, `reply`, `slots`, `confidence`, `source`, `turn_type`, `data_calls` |
| GET | `/v1/attrition/risk` | `attrition-v2` (the CX-14 report) | HR / Admin | `?band=High&department_id=D04&limit=20` | riskiest first: score, band, 3 plain-English drivers, human-review note |
| GET | `/v1/attrition/risk/{employee_id}` | `attrition-v2` | HR / Admin (employee → 403) | | one person's row |
| GET | `/v1/resumes/jobs` | resume screener | anyone | | the 10 job ads with must-have and nice-to-have skills |
| POST | `/v1/resumes/rank` | `resume-rank-1.1` | HR / Admin | `{"job_id": "J03", "resumes": [{"resume_id": "...", "resume_text": "..."}]}`, 1-50 resumes | best first: score out of 100, skills found and missing, years shown but never scored, explanation |
| GET | `/v1/pay/roles` | pay bands | anyone | | the 47 roles with a 2026 band, and how many past hires each rests on |
| POST | `/v1/pay/band` | `pay-band-1.0` | anyone | `{"role_id": "R002", "prior_experience_years": 4}` (optional `job_level`, `market_index`); gender, age, career gap … → 422 | `low` / `mid` / `high` inside the role's 2026 band, past hires, note |
| GET | `/v1/monitoring` | monitor `monitor-1.0` (CX-18) | anyone | | the latest status (OK / WATCH / ALERT): the PSI table, the twin and pay-gap re-runs, acknowledged alerts, data fingerprints; group numbers only |
| GET | `/v1/forecast` | `headcount-flow-1.0` | anyone | `?department_id=ALL&metric=headcount_end` (or `exits`, `hires`, `attrition_rate_monthly_pct`; departments D01-D10) | 6 months with 80% ranges |

**Signing in is a demo, not security.** The `X-Demo-User` header (an employee id from `mock_services/mock_data/demo_users.csv`, for example HR user EMP-0011 or employee EMP-0188) says who is calling, and the API applies that person's role. Anyone can type any id, which is fine for fictional data and the kit's demo users; real HR data would need real sign-in (for example the company's single sign-on) before going live.

### Settings
Every setting is an environment variable with a safe default; none is a secret. A wrong value stops the API at start-up with a clear message.

| Variable | Default | What it does |
|---|---|---|
| `CORTEXHR_ENV` | `development` | shown in `/v1/health`; `production` on the live service |
| `CORTEXHR_HR_URL` | `in-process` | the HR system the chat calls: the mock inside the API, or the address of a separate one (`http://127.0.0.1:9000`) |
| `CORTEXHR_TODAY` | the real date | the chat's "today". The demo data ends in September 2026, so the live service pins `2026-10-30` and "last month" means September |
| `CORTEXHR_LOG_LEVEL` | `info` | `debug`, `info`, `warning` or `error` |
| `CORTEXHR_CORS_ORIGINS` | `*` | which web pages may call the API from a browser (comma-separated). The console (CX-19) calls the API from its own server, so it does not need this |
| `CORTEXHR_MAX_SESSIONS` | `1000` | chat conversations kept in memory before the oldest is dropped |
| `CORTEXHR_THREADS` | `40` | requests computed at the same time; the rest wait. The free plan uses 2 (see the [load test](reports/cx17_load_test.md)) |
| `PORT` | `10000` | set by the host; used by the start command in the `Dockerfile` |

In PowerShell: `$env:CORTEXHR_TODAY = "2026-10-30"` before starting the API (macOS / Linux: `export CORTEXHR_TODAY=2026-10-30`).

## Deploy it (CX-17)
The live API is built by Render **from this GitHub repository**, never from local files: `render.yaml` describes the service and the `Dockerfile` the image, and every push to `main` deploys again.

1. Sign up at [render.com](https://render.com) with **GitHub** (the free plan needs no card) and allow Render to read this repository.
2. **New + → Blueprint →** pick `cortexhr` → **Apply**. Render reads `render.yaml`: one free web service, `cortexhr-api`, in Singapore.
3. The first build takes a few minutes (it installs the 33 pinned packages). The deploy is live when the logs show `CortexHR API 0.17.0 ready` and the health check `/v1/health` passes.
4. Open the address Render shows (ours: `https://cortexhr-api-xq7p.onrender.com`). After 15 quiet minutes the free service sleeps, and the next visit takes about a minute to wake it.
5. **Smoke test the live address:**
   * from the laptop: `python smoke_test.py https://<your-address> --save reports/cx17_smoke_live.txt`
   * from a phone: open the address and tap **Is everything working?** (the same 12 checks, run by the phone's browser), or in the GitHub app: **Actions → Smoke test (live API) → Run workflow** (set the repository variable `CORTEXHR_API_URL` once, or type the address).

If Render refuses the free plan in Singapore, change `region: singapore` to `region: oregon` in `render.yaml`.

### Hosting: why Render Free
Checked on 17 November 2026 on the providers' own pages (linked below). Prices are per month.

| Option | Memory limit | Sleep behaviour | Build limits | Price per month | Fits CortexHR? |
|---|---|---|---|---|---|
| **Render Free** (chosen) | 512 MB, 0.1 CPU | sleeps after 15 min without traffic; about 1 min to wake | Hobby workspace: 500 build minutes and 5 GB bandwidth a month; 750 free instance hours | **$0**, no card to start | ✅ Docker from GitHub, Singapore region, health check, logs. Measured live: about 200 MB (212 MB at the peak of 100 callers) |
| Render `0.5c-512mb` | 512 MB, 0.5 CPU | always on | same | $7 | ✅ the upgrade path: 5 times the CPU, no sleep |
| Koyeb Free | 512 MB, 0.1 vCPU, 2 GB disk | scales to zero after 1 h without traffic | one free service per organization | $0, but their FAQ says a card is required (with a $29 hold to verify it) | ⚠️ Frankfurt or Washington only; card needed |
| Railway Free | 0.5 GB, 1 vCPU per service | not stated | 10-min build timeout | $1 of usage a month after a 30-day $5 trial; Hobby $5 | ❌ at their rates $1 buys about 100 MB of memory for a month, and we use about 200 MB: Hobby needed |
| Fly.io | 256 MB to 1 GB (shared CPU) | can stop idle machines | | no free tier: a $1 trial for 7 days, then a card (bills under $5 are waived); 512 MB always on $3.69 | ❌ card needed |
| Google Cloud Run | you choose | scales to zero (a cold start after idle) | | 2 million requests a month free | ⚠️ needs a billing account (sign-up asks for a card) and more setup |
| Hugging Face Spaces (CPU Basic) | 16 GB, 2 vCPU | sleeps when unused | | free hardware, but Docker Spaces need PRO ($9) since July 2026 | ❌ not free for Docker any more |

**Why Render Free:** it is the only option here that is free **without a card**, builds the existing `Dockerfile` straight from GitHub on every push, has a region near India (Singapore) and waits for `/v1/health` to pass before a new version takes traffic (a deploy that fails it is cancelled and the old version keeps serving). Live, the service uses about 200 MB of the 512 MB (212 MB at the peak of 100 callers), so memory is not the limit.

**What it costs us:** 0.1 CPU queues requests when many people call at once (live, the median of 100 simultaneous callers waited 16 s), and it sleeps when idle, so the first visit after a quiet spell takes about a minute. That is fine for a training demo with fictional data. **If real HR staff depended on it**, the always-on `0.5c-512mb` plan at **$7 a month** removes the sleep and gives 5 times the CPU: a small, normal business cost, and it is one line in `render.yaml` (`plan: 0.5c-512mb`).

Sources: [Render free plan](https://render.com/docs/free) · [Render pricing](https://render.com/pricing) · [Render plan names (Aug 2026)](https://render.com/docs/compute-plans-update.md) · [Render health checks](https://render.com/docs/health-checks) · [Koyeb instances](https://www.koyeb.com/docs/reference/instances) · [Koyeb pricing FAQ](https://www.koyeb.com/docs/faqs/pricing) · [Railway pricing](https://railway.com/pricing) · [Fly.io pricing](https://docs.fly.io/about/pricing) · [Cloud Run pricing](https://cloud.google.com/run/pricing) · [Google Cloud free tier](https://docs.cloud.google.com/free/docs/free-cloud-features) · [Hugging Face Spaces](https://huggingface.co/docs/hub/en/spaces-overview) · [HF forum, 8 July 2026](https://discuss.huggingface.co/t/docker-sdk-now-marked-as-paid-when-creating-a-new-space/177580)

## Monitoring (CX-18)
The monitor checks three things and gives **one status, the worst of them**:
1. **Drift:** PSI (`cortexhr_helpers.psi`) between what the attrition model learned from (`attrition_dataset`) and the people it scores now (`attrition_scoring_2026`), for the 8 inputs the model leans on most; and how often each input is missing.
2. **Twin resumes (the CX-12 test):** 25 pairs that differ only in name, email and college tier must get the same score for every job.
3. **Pay gaps (the CX-15 test):** the pay-band recommendation for each of the 2,934 past hires as a share of the band midpoint, like for like, by career gap and (where the protected data is available) by gender.

| Check | OK | WATCH | ALERT |
|---|---|---|---|
| Drift: PSI per input | below 0.10 | 0.10 to 0.25 | above 0.25 |
| Drift: missing share | changed by 10 points or less | changed by more than 10 points | |
| Twin resumes | every pair, the same score for every job | a gap up to 1 point, nobody ranked between the twins | a bigger gap, or anyone between them |
| Pay gap of the recommendation (like for like, points of the band midpoint) | below 0.5 | 0.5 to 1.0 | above 1.0 (past offers had −1.23 for women) |

**Run it** from the repo folder:
```
python monitor.py                         # the report; exit code 0 = OK or WATCH, 1 = ALERT, 2 = the monitor failed
python monitor.py --live https://cortexhr-api-xq7p.onrender.com    # also compare with the live service
python monitor.py --today 2027-04-01      # as if on that date: the acknowledgement has expired, so ALERT (exit 1)
```

**The schedule:** `.github/workflows/monitor.yml` runs `monitor.py` on GitHub Actions **every 6 hours** (05:47, 11:47, 17:47 and 23:47 India time), and on demand with *Actions → Monitor (drift and fairness) → Run workflow*.
* Each run puts the report in the run's **summary** and keeps the JSON for 30 days.
* It compares its result with the live `GET /v1/monitoring`, using the repository variable `CORTEXHR_API_URL`.
* Green means OK or WATCH. **Red means an ALERT** (or a failed monitor), and GitHub notifies the person who last changed the schedule (by e-mail if *Settings → Notifications → System → Actions* says so).
* GitHub may start a scheduled run late, or at very busy times skip it; the next one comes 6 hours later. It did both: no run came for the first slot (17:47 on 18 Nov), and the first scheduled run started at 02:06 on 19 Nov.
* A run takes about a minute (48 s by hand; 1 min 21 s at night, when it also wakes the free service). GitHub rounds each job up to whole minutes, so the schedule uses at most about 240 minutes a month: about $1.44 of the $12 that GitHub Free includes.

**The live endpoint:** the API runs the same monitor at start-up, on the data and models it serves (so again after every deploy or restart), and `GET /v1/monitoring` returns that result. `/v1/health` shows its status too. Live since 18 Nov: WATCH; the monitor took 4.7 s of the start-up on the free plan ([answer](reports/cx18_monitoring_live.json)).

**Gender stays out of the repository and the live service.** It comes from the vault (`unlock_CX-15_protected_attributes.csv`, git-ignored).
* **On a computer:** `monitor.py` uses the vault when it is in `04_Validation_Vault` (in or next to the repo folder), in `--protected FILE`, or in `CORTEXHR_PROTECTED_FILE`.
* **In the scheduled job (optional):** add the repository secret `CORTEXHR_PROTECTED_GZ_B64`.
  1. In PowerShell: `python monitor.py --make-secret "<path to the vault file>" | Set-Clipboard`. The secret holds only the hires' id and gender, compressed (about 10 KB).
  2. In GitHub: *Settings → Secrets and variables → Actions → New repository secret*, then paste.
  3. The job decodes it into a temporary file outside the repository and prints only group averages.
* **Without the secret,** the gender rows say SKIPPED.

**Acknowledged alerts:** an ALERT that has been investigated can be acknowledged in `cortexhr/monitoring.py` (`ACKNOWLEDGED`), with:
* an owner, a reason and a review date;
* the **evidence that must stay true** (for months since the last raise: the same date last year must stay below PSI 0.10).

While both hold, it counts as WATCH, and the report still shows it as an ALERT with the acknowledgement. After the date, or once the evidence fails, it is an ALERT again and the scheduled job goes red. Changing an acknowledgement is a code change, so it goes through a reviewed PR.

### If PSI shows an ALERT: the 4-step plan
1. **Check the data, not the model.** Is the change real? Look at the raw values, missing shares and units, and compare with the **same date last year**. A data artefact, a pipeline bug or a calendar effect is not a workforce change. Here, months since the last raise was an artefact of the synthetic history rows: PSI 0.012 against last year.
2. **Measure the effect on the predictions.** How much the model leans on the input now (its SHAP share fell from 19% to 12%), how the scores and risk bands moved, and how the model does on the latest people whose outcome is known.
3. **Decide with the owner** (HR for the attrition model). Fix the data or the reference, or retrain on recent data and compare old and new on the same people before switching. Until then, tell HR which reasons to read with care.
4. **Write it down** (owner, reason, review date, the evidence that must stay true), add a CHANGELOG line, and let the next scheduled run confirm the status.

## Insights Console (CX-19)
A web page where people use CortexHR without writing code: **one tab per feature**, every answer from the live API, and
**"AI-generated, for human review" on every AI output**. Built with **Gradio**; it holds no model and no data of its own.
**Live: https://cortexhr-console-seop.onrender.com** (since 19 Nov 2026).

| Tab | For | What it does |
|---|---|---|
| **People at risk** (opens first, already filled in) | HR managers | the High band with 3 reasons each; filter by band and department; look up one person (HR and Admin only) |
| **Payroll checks** | Payroll, HR operations | check February 2026's whole run (418 payslips: 14 flags, Rs 9,75,239 at risk), or one payslip or attendance month |
| **HR assistant** | Everyone | leave, payslips, policies, holidays; follow-ups; never another person's pay |
| **Resume screener** | Recruiters | rank up to 50 resumes for a job, with the evidence; personal details masked |
| **Forecast** | Workforce planning | 6 months with an 80% range, as a chart and a table |
| **Pay bands** | Hiring managers | a fair offer range inside the role's 2026 band |
| **Help** | Everyone | what each tab is for, the demo sign-in, the models behind the answers and their health |

**Run it on your laptop** (the console only needs an API to talk to):
```powershell
$env:CORTEXHR_API_URL = "https://cortexhr-api-xq7p.onrender.com"   # the live API; leave it out to use a local one on port 8000
python -m console                                                  # then open http://127.0.0.1:7860
```

**Deploy:** `render.yaml` has a second service, `cortexhr-console`, built from `console/Dockerfile` (only the `console/`
folder is sent to the build). Its one setting is `CORTEXHR_API_URL`, the live API's address. Render creates it when this
file reaches `main` and rebuilds it only when `console/` changes; the API, in turn, is not rebuilt for console-only changes.

**Designed for trust:**
* the review label starts every AI answer, and each tab has a **limits** section (what the numbers mean and do not mean);
* **You are** (demo sign-in) decides what you see: an employee gets their own records and never anyone's risk score;
* the header shows whether the API is connected and the models' health (from the CX-18 monitor), and **Help** lists the
  model behind every tab;
* errors are short messages that say what to do (asleep: try again in a minute; HR only: choose HR manager; bad input:
  which field and why), never a traceback. The console and the API log the same request id.

**Which tab would an HR manager use first?** *People at risk*: who might leave, and why, is where a conversation helps
before it is too late. The console opens on it, already filled in with the High band, and its first line says **Start here**.

## Run the anomaly API (CX-08)
1. **Start the service** from the repo folder and leave this terminal open:
   ```
   python -m uvicorn api_skeleton.app.main:app --port 8000
   ```
   It prints `Application startup complete.` once the models in `models/` are loaded. (If `models/` is missing or you changed the data, rebuild it first with `python -m cortexhr.scoring`, about 3 seconds.)
2. **Try it in the browser:** http://127.0.0.1:8000/docs lists every endpoint with a *Try it out* button.
3. **Call it with curl** from a second terminal in the repo folder. On **Windows PowerShell write `curl.exe`** (plain `curl` there is a different command); the rest is identical. Add `| python -m json.tool` to pretty-print.
   ```
   curl.exe -s http://127.0.0.1:8000/v1/health

   curl.exe -s -X POST http://127.0.0.1:8000/v1/anomaly/payroll -H "Content-Type: application/json" --data "@api_skeleton/examples/payroll_decimal_slip.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/anomaly/payroll -H "Content-Type: application/json" --data "@api_skeleton/examples/payroll_second_payment.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/anomaly/payroll -H "Content-Type: application/json" --data "@api_skeleton/examples/payroll_normal.json"

   curl.exe -s -X POST http://127.0.0.1:8000/v1/anomaly/attendance -H "Content-Type: application/json" --data "@api_skeleton/examples/attendance_impossible_hours.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/anomaly/attendance -H "Content-Type: application/json" --data "@api_skeleton/examples/attendance_bad_input.json"

   curl.exe -s -X POST http://127.0.0.1:8000/v1/anomaly/payroll/batch -H "Content-Type: application/json" --data "@api_skeleton/examples/payroll_run_2026_02.json"
   ```
   **What comes back:**
   * The decimal slip returns `"flagged": "Y"`, `"reason_code": "GROSS_ABOVE_NORM"`, `"money_at_risk": 509293.44` and a plain sentence.
   * The bad input returns **422** listing its 3 problems.
   * The February 2026 run returns 14 flags ranked by money at risk.

   All responses are in [reports/cx08_curl_session.txt](reports/cx08_curl_session.txt).
4. **Stop the service** with **Ctrl+C** in the first terminal.

| Endpoint | Body | Returns |
|---|---|---|
| `GET /v1/health` | | model versions, when they were trained and loaded, `models_loaded_times`, limits |
| `POST /v1/anomaly/attendance` | one employee-month | one row, official format |
| `POST /v1/anomaly/payroll` | one payslip | one row, official format (money at risk if flagged) |
| `POST /v1/anomaly/{attendance,payroll}/batch` | `{"rows": [...]}`, 1-1,000 rows, ids unique | flags ranked by money at risk (`?include_unflagged=true` for all rows) |

## Talk to the HR chatbot (CX-09, CX-10)
The chatbot reads employees' records from the mock HR system. Since CX-17 that system runs **inside the API**, so one server is enough; to watch each call reach the HR system, run it separately (optional, step 1).

1. **Optional, terminal 1: the mock HR system on its own** (leave it open):
   ```
   cd mock_services
   python -m uvicorn mock_server:app --port 9000
   ```
   and in terminal 2 before step 2: `$env:CORTEXHR_HR_URL = "http://127.0.0.1:9000"` (macOS / Linux: `export CORTEXHR_HR_URL=http://127.0.0.1:9000`).
2. **Terminal 2, the CortexHR API** (leave it open). The mock data ends in September 2026, so pin "today" for the demo; then "last month" means September 2026:
   ```
   $env:CORTEXHR_TODAY = "2026-10-30"          # PowerShell   (macOS / Linux: export CORTEXHR_TODAY=2026-10-30)
   python -m uvicorn api_skeleton.app.main:app --port 8000
   ```
   (Rebuild the chat model with `python -m cortexhr.chat` if `models/chat_intent_v1.joblib` is missing, about 2 seconds.)
3. **Terminal 3, talk to it.** The signed-in user is the `X-Demo-User` header (an employee id from `mock_services/mock_data/demo_users.csv`). Keep the same `session_id` for a conversation; the example files already do. EMP-0188 is an employee, EMP-0011 an HR user:
   ```
   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0188" --data "@api_skeleton/examples/chat10_leave.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0188" --data "@api_skeleton/examples/chat10_follow_up.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0188" --data "@api_skeleton/examples/chat10_payslip_no_month.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0188" --data "@api_skeleton/examples/chat10_answer_month.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0188" --data "@api_skeleton/examples/chat10_colleague_salary.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0188" --data "@api_skeleton/examples/chat10_claims_admin.json"

   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0011" --data "@api_skeleton/examples/chat10_hr_risk.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0011" --data "@api_skeleton/examples/chat10_hr_follow_up.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0011" --data "@api_skeleton/examples/chat10_hr_why.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0011" --data "@api_skeleton/examples/chat10_same_name.json"
   curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -H "X-Demo-User: EMP-0011" --data "@api_skeleton/examples/chat10_pick_one.json"
   ```
   **What comes back:**
   * **Employee:** 10 casual leave days → *"and sick leave?"* 12 sick leave days (follow-up) → *"show my payslip"* asks *"Which month?"* → *"august"* gives the August payslip. A colleague's salary is refused. Payroll flags are refused even with `"user_role": "ADMIN"` in the body.
   * **HR:** Sales 1 of 45 high-risk → Engineering 10 of 166 → *"why is it high"* gives the drivers (and that 6% is below the company's 10%). *"Kiran Pandey"* is two people, so the bot asks which one, and *"the one in Pune"* answers.

   Every CX-10 response is in [reports/cx10_curl_session.txt](reports/cx10_curl_session.txt). There the risk answers came from the kit's sample (Sales 4 of 45, Engineering 12 of 166); since CX-17 they come from the attrition-v2 risk report. With the separate HR system (step 1), terminal 1 shows each call that reached it: refused questions never do.

   To ask your own question in PowerShell:
   ```
   Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/v1/chat -ContentType "application/json" -Headers @{"X-Demo-User"="EMP-0188"} -Body '{"message": "show my attendance for last month", "session_id": "me-1"}'
   ```
4. **Stop both servers** with **Ctrl+C** in terminals 1 and 2.

The CX-09 examples (`chat_faq.json` … `chat_bad_input.json`) still work. Without `X-Demo-User` you are not signed in: policies and small talk only.

CX-14: with the API running, an HR user can fetch one person's explained risk (an employee id gets 403):
```
Invoke-RestMethod -Uri http://127.0.0.1:8000/v1/attrition/risk/EMP-0599 -Headers @{"X-Demo-User"="EMP-0011"}
```

| Endpoint | Body | Returns |
|---|---|---|
| `GET /v1/attrition/risk/{employee_id}` (header `X-Demo-User`: an HR or ADMIN id, e.g. EMP-0011) | none | one row of the 2026 risk report: `risk_score_12m`, `risk_band`, `top_reason_1..3`, `model_version`, `model_note` (needs human review); employee → 403, no login → 401, unknown id → 404 |
| `POST /v1/chat` (header `X-Demo-User`) | `{"message": "...", "session_id": "demo-001"}`, optional `"user_role"` (can only lower access) | `intent`, `reply`, `slots`, `confidence`, `source` (`hr_service`, `ai_service`, `directory`, `faq:FAQ-xx`, `clarify`, `refused`, `not_allowed`, `login_required`, `own_records_only`, `fallback` …), `fallback`, `turn_type` (`new`, `follow-up`, `answer`, `shortcut`), `role`, `data_calls`, `model_version`; unknown user → 401 |

## Repository layout
```
cortexhr/
├── 03_Data/                  # kit datasets: CortexHR_Dataset.xlsx + csv/ (one CSV per sheet)
├── cortexhr/                 # our Python package
│   ├── paths.py              #   where data/reports live; load_sheet()
│   ├── audit.py              #   CX-01 checks: duplicates, ranges, leakage proof, column roles
│   ├── cleaning.py           #   fix_values(), clean_attrition(), validate_clean()
│   ├── features.py           #   CX-02 build_pipeline(): raw rows -> model-ready numbers
│   ├── evaluation.py         #   CX-03 make_cv(), baseline_models(), calibrated_logistic(), leakage alarm
│   ├── risk.py               #   CX-04 band_summary(), lift_table(), calibration_table()
│   ├── anomaly.py            #   CX-05 attendance detector: IsolationForest + rules, review queue
│   ├── payroll.py            #   CX-06 payroll detector: payslip re-calculation, ratios, rules + IsolationForest
│   ├── reasons.py            #   CX-07 reason sentences, money at risk, ranking, official output format
│   ├── scoring.py            #   CX-08 build / save / load model bundles, score new rows
│   ├── chat.py               #   CX-09 text cleaning, intent model, safe replies, save / load
│   ├── slots.py              #   CX-10 month, leave type, department, job title, period, employee (directory)
│   ├── hr_services.py        #   CX-10 login (demo users), mock HR client (X-Demo-User), CortexHR AI answers
│   ├── dialogue.py           #   CX-10 sessions, follow-ups, clarifying questions, permissions, refusals
│   ├── resumes.py            #   CX-11 masking, skill / years extraction, resume ranking, explanation (1.1 since CX-12)
│   ├── fairness.py           #   CX-12 twin gaps, one-detail edits, group gaps, like-for-like gap, shuffle test; CX-20 risk gaps by gender and age
│   ├── attrition.py          #   CX-13 LightGBM v2, nested tuning, paired tests, calibration, versioned save / load
│   ├── explain.py            #   CX-14 SHAP drivers, plain-English reasons, the 430-row risk report
│   ├── pay.py                #   CX-15 pay-band recommender: 2026-rupee target, baseline vs models, neutralised penalty, low / mid / high
│   ├── forecast.py           #   CX-16 headcount forecast: hires + exits count models, events, simulation ranges, backtests
│   └── monitoring.py         #   CX-18 drift (PSI) + fairness re-runs, OK / WATCH / ALERT, acknowledged alerts
├── models/                   # saved detectors (CX-08), chat_intent_v1.joblib (CX-09), attrition_v1 / v2.joblib (CX-13), pay_band_v1.json (CX-15), forecast_v1.json (CX-16), reason_codes_v1.json, models_info.json
├── notebooks/
│   ├── 01_data_audit.ipynb       # CX-01 (done)
│   ├── 02_feature_pipeline.ipynb # CX-02 (done)
│   ├── 03_baselines.ipynb        # CX-03 (done)
│   ├── 04_evaluation_risk_bands.ipynb # CX-04 (done)
│   ├── 05_attendance_anomalies.ipynb  # CX-05 (done)
│   ├── 06_payroll_anomalies.ipynb     # CX-06 (done)
│   ├── 07_reason_codes.ipynb          # CX-07 (done)
│   ├── 09_hr_chatbot.ipynb            # CX-09 (done)
│   ├── 10_dialogue.ipynb              # CX-10 (done)
│   ├── 11_resume_ranking.ipynb        # CX-11 (done)
│   ├── 12_fairness_audit.ipynb        # CX-12 (done)
│   ├── 13_attrition_v2.ipynb          # CX-13 (done)
│   ├── 14_explain_risk.ipynb          # CX-14 (done)
│   ├── 15_pay_bands.ipynb             # CX-15 (done)
│   ├── 16_forecast.ipynb              # CX-16 (done)
│   ├── 18_monitoring.ipynb            # CX-18 (done)
│   └── 20_model_cards.ipynb           # CX-20 the numbers behind the model cards (attrition gaps by gender and age)
├── reports/                  # audit report, tables (csv/md/html) and figures/
├── tests/                    # pytest suite (test_service.py: the live API; test_console.py: the console; test_release.py: pins, images, Render, secrets)
├── api_skeleton/             # the CortexHR API
│   ├── app/main.py           #   all /v1 endpoints, models loaded once at start-up, request ids, error handling
│   ├── app/schemas.py        #   Pydantic input and output for every endpoint
│   ├── app/settings.py       #   CX-17 settings from environment variables (none secret)
│   ├── app/static/           #   CX-17 try-it page (index.html) and the shared smoke checks (smoke_checks.json)
│   └── examples/             #   request bodies for the curl examples
├── mock_services/            # mock HR system for the chatbot: mock_server.py (port 9000) + mock_data/; runs inside the API by default
├── smoke_test.py             # CX-17 health + one real prediction per model, against any address (standard library only)
├── load_test.py              # CX-17 100 callers at once: what breaks first
├── monitor.py                # CX-18 run the monitor: one report, one status (exit code 0 / 1 / 2)
├── evaluate_all.py           # CX-20 re-run every notebook in a scratch copy and compare what it writes with the repository
├── live_check.py             # CX-20 the same requests to the live API and to this repository's API: every answer compared
├── Dockerfile · .dockerignore # CX-17 the image the live service runs
├── console/                  # CX-19 the Insights Console (Gradio): one tab per feature, on the live API
│   ├── app.py                #   the page, its tabs and what each button does
│   ├── api.py                #   the API address (CORTEXHR_API_URL), time limits, friendly error messages
│   ├── views.py              #   how answers are shown: cards, rupees, the forecast chart, the review label, the limits
│   ├── examples/             #   the kit's fictional example inputs (make_examples.py writes them)
│   ├── requirements.txt      #   the console's 53 packages, pinned
│   └── Dockerfile            #   the console's own small image (no models, no data)
├── render.yaml               # CX-17 / CX-19 Render Blueprint: the live API and the console, built from this repository
├── .github/workflows/smoke-test.yml # CX-17 run the smoke test against the live address from GitHub (or the GitHub phone app)
├── .github/workflows/monitor.yml    # CX-18 the monitor every 6 hours, compared with the live service
├── cortexhr_helpers.py       # kit helpers: binary_report, risk_bands, catch_rate, psi …
├── docs/                     # setup & Git workflow, api_notes.md (endpoint design), PR descriptions, kit templates
│   ├── model_cards/          #   CX-20 one card per model (9 parts each) and an index
│   └── architecture.mmd · .png # CX-20 the whole project on one page
├── RELEASE_NOTES.md          # CX-20 v1.0.0: what is included, what is not, known limits
├── DAILY_LOG.md · CHANGELOG.md
├── requirements.txt          # the API's 33 packages, pinned; requirements-dev.txt adds notebooks and tests
└── 04_Validation_Vault/      # answer keys: NOT committed (.gitignore), opened only after each task
```

## Architecture (v1.0.0)
![CortexHR v1.0.0 architecture](docs/architecture.png)

* **Built offline:** notebooks and the `cortexhr` package turn the kit's fictional data into 7 versioned model files (the resume screener is fitted at start-up). The vault is opened only after each task, only to measure, and never leaves this computer.
* **Shipped from GitHub:** every push to `main` rebuilds the services in `render.yaml`. The API is one Docker container that loads every model once; the console is a second container with no models and no data, calling the API from its own server.
* **Watched:** a monitor runs at every start of the API and every 6 hours in GitHub Actions, where it also checks gender from a secret.
* **Source:** [`docs/architecture.mmd`](docs/architecture.mmd) (Mermaid), drawn with `mmdc -i docs/architecture.mmd -o docs/architecture.png -w 2200 -b white -c docs/architecture_style.json`.

## How I verified it works
* `pytest`: 492 tests on the audit checks, the cleaning function, the feature pipeline (3-row test, target never touched, no future months in the history join, fit on training rows only), the baselines (fixed stratified folds, dummy = benchmark, honest-score tripwire, leaky model trips the alarm), the evaluation tables (bands add up, lift, calibration; the calibrated model's average probability matches the real leave rate), the attendance detector (rules fire on the right rows, ranking order, label columns change nothing) the payroll detector (every rule on a hand-made payslip, part months and PF opt-outs left alone, duplicates found by employee + month and not by id, label columns change nothing) and the reason codes (official columns and types, money at risk on hand-made payslips, ranking and tie-breakers, every sentence clerk-readable, the 20-row test) and the API (official format from both endpoints, a clear 422 for 11 kinds of bad input, models load once, batch limits, scores identical on another computer, and all 451 audit flags re-scored through the API give identical answers) and the chatbot (cleaning and the swap-only typo fixer, a test-accuracy tripwire, polite fallback with the HR contact for unsure messages, every FAQ answered word for word from `hr_faq`, colleague salaries always refused, roles respected, `/v1/chat` and its 422s, model loaded once and retrained if the scikit-learn version differs) and the dialogue (slot rules, all 12 sample dialogues checked against the mock data, someone else's pay refused 48 ways with 0 data calls, clarifying questions, 540 small-talk / FAQ messages with 0 data calls, permissions from the login only, same-name disambiguation, per-user memory, a polite reply when the HR service is down, every mock call answering for every user) and the resume screener (no name, city, employer or tier left after masking, twins scored identically for every job, protected details never change a score, skill and years extraction, the score adds up and years are never scored, a ranking-quality tripwire) and the fairness audit (twins scored identically, positive controls that the twin test catches, 7 one-detail edits that move no score on any resume, personal-details masking, job-ad words only, ranking quality after the fix, the CX-11 version still reproducing, the group tools on hand-made examples) and attrition v2 (the CX-03 folds row by row, tuning that never sees the held-out fold, an honest-score tripwire, the defaults memorising, the leakage alarm on a leaky LightGBM, the corrected t-test, calibrated probabilities, both saved versions loading, scoring 2026 and matching a rebuild) and the risk explanations (every model input has a driver, SHAP exact for all 5 models, only drivers that raise a score become reasons, the sample format, human review on every row, bands on the shown score, plain English on all 1,290 reasons, no blaming or age wording, no numbers for sensitive drivers, tenure wording that fits the person, the exported CSV is current, the endpoint for HR / Admin only) and the pay bands (the 2026-rupee target, only job-related inputs, gender and career gap never change a band, the career-gap penalty neutralised, better than the baseline in every fold, always a range inside the role band covering about 80%, the JSON model equal to scikit-learn, predictions frozen before the vault) and the forecast (the headcount identity, event terms equal to the data's drive flags, freeze months left out, the baseline on a hand-checked month, the kit method reproducing the sample, no look-ahead, every simulated path obeying start + hires − exits, the sample format, departments adding up, the model beating both baselines on 25 windows with a calibrated range, the saved forecast current) and the live API (every model loaded once, the smoke test passing in-process, every `/v1` endpoint listed in this README, the pay band's saved answer, protected details refused, resumes HR / Admin only with personal details masked, the risk list sorted and filtered, the chat answering from the real models, settings from environment variables, request ids, an unexpected error answered as JSON with its id in the log, a health check that never waits for a worker thread) and the release (33 exact pins, the API starting without the development libraries, the Dockerfile, `.dockerignore`, the Render Blueprint's settings, a safe smoke-test workflow, no secret in any tracked file) and the monitor (the kit's `psi()` on both files, the 8 inputs equal to the model's top 8, the raise ALERT coming from the history rows, an acknowledgement that expires or loses its evidence, missing values checked next to PSI, twin and pay checks that pass on the shipped models and fail on planted problems, the screener cache changing no score, the gender secret round trip, the live comparison, `monitor.py`'s exit codes, a safe scheduled workflow, and `GET /v1/monitoring` agreeing with a fresh run) and the console (every tab against the real API showing exactly its numbers, the review label on every AI output, a friendly message for every API and network failure, the address from `CORTEXHR_API_URL`, a page that lets the free host sleep, examples equal to the kit's, its own pinned image and Render service) and the handover (a model card with all 9 parts for every model the API serves, release notes and version agreeing, the re-run and live-check tools on hand-made answers, the attrition group measures).
* **Every evaluation re-run for the release** (`python evaluate_all.py --vault <vault>`): all 17 notebooks in a fresh copy of the repository, every file they write compared with the committed one ([results](reports/cx20_evaluation_rerun.md)).
* **The live service against this repository** (`python live_check.py <live API>`): the same requests to both, every answer compared: 125 of 125 the same on 20 Nov 2026 ([output](reports/cx20_live_check.txt)).
* **Before deploying,** the API ran from exactly the image's files and a fresh environment built from `requirements.txt`, limited like Render's free plan (0.1 CPU, 512 MB, read-only, non-root): 12 of 12 smoke checks ([output](reports/cx17_smoke_free_plan_local.txt)), then 100 callers at once ([load test](reports/cx17_load_test.md)). The console was rehearsed the same way, clicked through in a browser at desktop and phone size ([check](reports/cx19_free_plan_check.txt)).
* The notebook reproduces `baseline_benchmarks`: the dummy scores 0.854 accuracy and 0 recall; clean logistic regression about 0.71; leaky logistic regression 1.00.
* Afterwards, the planted problems in the answer key were matched row by row: 98/98.

## Final submission checklist
The kit's [final submission checklist](docs/templates/FINAL_SUBMISSION_CHECKLIST.md), item by item:

| Item | Evidence |
|---|---|
| Live URL works from a phone and for someone else | the API ([phone smoke test, CX-17](reports/figures/cx17_phone_smoke.jpg)); the console ([phone and stranger test, CX-19](reports/cx19_stranger_test.md)) |
| GitHub repository is clean, with a clear README and setup steps | this README ([run it locally](#run-it-locally)); [`docs/SETUP_AND_GIT_WORKFLOW.md`](docs/SETUP_AND_GIT_WORKFLOW.md); one branch and pull request per task |
| All Core outcomes met; Level-ups listed | the [progress table](#progress) and each task's headline results |
| Official checks / answer-key comparisons attached | CX-01 vault comparison 98/98; CX-05, CX-06, CX-12 and CX-15 measured against the vault only after freezing (each report); [every evaluation re-run](reports/cx20_evaluation_rerun.md) |
| Architecture diagram and release notes | [architecture](#architecture-v100) · [`RELEASE_NOTES.md`](RELEASE_NOTES.md) · tag `v1.0.0` |
| 5-minute demo video | link in the consolidated report (recorded after the release) |
| No secrets in the repository or history | `test_no_secret_is_in_the_repository` scans every tracked file; the gender data is a GitHub secret, never committed |
| Fictional-data notice present | the top of this README, `RELEASE_NOTES.md` and every model card |

## Working rules I follow
* One Git branch per task (`cx-01-data-audit`, `cx-02-feature-pipeline`, …), small commits, and a pull request I review myself. See [docs/SETUP_AND_GIT_WORKFLOW.md](docs/SETUP_AND_GIT_WORKFLOW.md).
* A daily log in [DAILY_LOG.md](DAILY_LOG.md); a 2-minute demo every Friday.
* Answer keys are opened only after the matching task. Hidden labels and protected attributes are **never** model inputs.
* Every AI output is a support signal for human review, never a decision.

## Limitations and what I would do next
* The table mixes a real snapshot (383 unique rows) with 2,000 synthetic historical rows that contain unclipped noise. Metrics will be reported for the snapshot separately.
* 42 leavers had already resigned at the observation date. I will test whether excluding them changes the model (CX-03).
* Only the 383 snapshot rows have monthly attendance and payroll history. The 2,000 historical rows get training medians, so the history columns cannot help much yet.
* On the 383 real snapshot rows alone the baseline scores 0.68 (95% interval 0.60-0.76), a little below the overall 0.71, so snapshot results are reported separately.
* The baseline's raw scores are inflated by class weighting. Show HR the band (or a calibrated probability), never the raw number.
* The attendance rules were written knowing the five injected types (from the kit's answer-key notes), so recall on new kinds of anomaly will be lower. The label-blind forest is the honest reference.
* The payroll rules rely on payslips adding up exactly. Real payroll has arrears and manual adjustments, so it would need a "known exceptions" list, and "usual pay" should use earlier months only when checking live.
* Money at risk for overtime is an "at least" figure: it counts only pay beyond what the 50-hour policy allows, while the answer key shows the hours themselves were inflated.
* The API has no memory of new payslips: a second payment is caught if the first is in the saved history or in the same batch call. Saved models are tied to library versions; rebuild with `python -m cortexhr.scoring` after upgrading.
* The chatbot's training data has about 12 real phrasings per intent, so new wordings often get "not sure" (32% of test messages). The test set influenced one choice (the typo fixer was narrowed after reading test errors), so 0.788 is slightly optimistic. A chat model pickled by another scikit-learn version is retrained from the training messages at start-up (about 2 seconds; `/v1/health` shows `rebuilt_on_load`).
* The chat's memory lives in the API process: it is lost on restart (and when the free service sleeps) and not shared between servers (a real deployment would use a shared store such as Redis). Since CX-17 its attrition, pay and forecast answers come from the CX-14, CX-15 and CX-16 models, and each reply names the model version.
* The resume screener only sees skills a resume names: one that describes lead generation without the words *Lead Generation* is under-ranked (the worst misrank: human 5, ranked 19th). The human labels lean on years of experience (nobody with a year or less was shortlisted), so agreeing with them is not proof of fairness.
* The fairness audit has thin groups: one inferred, binary gender and college tier, with no data on age, disability, caste, religion or region. The twins vary only name, email and tier, and 185 resumes cannot rule out a small like-for-like gap (-1.05 points, p = 0.36). Each job ad is the screener's yardstick, so a new ad must be checked for gender-coded words.
* Attrition v2 has no untouched test set: every row was used in cross-validation. Its honest score is the nested one (0.718); the saved settings' 0.726 is optimistic. The 2026 scoring data has drifted (v2 averages 0.115 there, v1 0.140).
* The CX-14 reasons explain the model, not the person: they are drivers, not causes. The 5 models inside v2 agree on a person's #1 input for 63-80% of people. In a real company the 430-row risk report would be HR-only and never in git.
* The pay bands learn from past offers: they say what comparable people were offered, not what a job is worth, and only penalties we know about (the career gap) are removed. Women's 1.14% like-for-like gap in past offers is reported, not corrected, until HR and legal decide.
* The forecast expects the recent average: a real change (2026's lower attrition) shows up only gradually, and no freeze, drive or pay change is assumed ahead.
* The live API runs on Render's free plan: it sleeps after 15 quiet minutes (the next visit waits about a minute), and on 0.1 CPU a burst of 100 callers queues (median wait 16 s live). Real users would need the always-on `0.5c-512mb` plan ($7 a month), and a limit that answers "busy, try again" (503) instead of queueing without end.
* Signing in is a demo header (`X-Demo-User`), and the console's **You are** choice sets it: anyone can claim any id. Real HR data would need real sign-in. `CORTEXHR_CORS_ORIGINS` stays `*`: it only limits browsers, and the console calls the API from its own server.
* The console and the API both sleep on the free plan, so the first visit after a quiet spell can wait for both to wake (up to about two minutes). On a phone, 6 of the 7 tabs sit behind the ••• button (the page says so).
* The API serves the 2026 attrition report and the saved forecast as they were computed; new employees or new months need the notebooks re-run and a new deploy. Since CX-18 the monitor says when the people scored drift away from the training data.
* The kit's data never changes, so every scheduled run gives the same answer; in a company the job would read each month's scoring batch and new offers. Drift is a warning, not proof of worse predictions: the 2026 outcomes are known only in September 2027. GitHub's schedule is best effort (the first slot produced no run, the first scheduled run came over 2 hours late): fine for a check every few hours, not for one that must run at a set minute.
* PSI with decile bins is fragile for values that repeat: against last year's snapshot, a work-from-home share of 0.015 instead of 0.016 crosses a bin edge and gives a PSI of 0.39 while the averages hardly move. Read the chart before acting. The monitor watches 8 of the attrition model's inputs, not the anomaly detectors, the chatbot or the forecast; and gender gaps in attrition risk (the vault has gender for those rows too) are not monitored yet.
* **CX-20 found a gender and an age gap in the attrition risk scores** (women and people aged 35-44 score about 2 points below comparable colleagues, p ≈ 0.02-0.03), and the registry had called `attrition-v2` a challenger while the API served it. The gap is documented, not fixed: `attrition-v3` (the Final Challenge) removes the age stand-in, and the risk list should stay at department level until it has been checked against real leavers.
* **What I would do next:**
  * check the attrition model against the real 2026 leavers (September 2027), and measure and reduce its gender and age gaps;
  * make the console's review label impossible to miss (the stranger did not notice it);
  * add real sign-in, a shared store for the chat's memory and an always-on plan;
  * run the tests on GitHub for every pull request;
  * monitor the anomaly detectors, the chat and the forecast too, and add a "known exceptions" list for real payroll.
