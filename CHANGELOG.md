# Changelog
Release notes for CortexHR. One entry per merged task.

## [Unreleased] · CX-20 Final Challenge: attrition-v3 without the age stand-in (20 Nov 2026)
A proposal on its own branch (`cx-20-final-challenge`), after release v1.0.0. Notes: [docs/final_challenge.md](docs/final_challenge.md).

### Added
- `attrition-v3` (`models/attrition_v3.joblib`): attrition-v2 without `total_experience_years` (Spearman 0.73 with age), with v2's settings, not re-tuned. Registered as a **challenger, not served**; card `docs/model_cards/attrition-v3.md`.
- `notebooks/21_final_challenge_attrition_v3.ipynb`, using a decision rule fixed before the run: (a) accuracy holds on the same folds, (b) no group further from its real leave rate. Results in `reports/cx20_challenge_attrition_v3.md` / `.csv` and `reports/figures/cx20_challenge_v2_v3.png`.
- `cortexhr/features.py`: `exclude=` for inputs a model version leaves out. `cortexhr/attrition.py`: `attrition-v3`, `V3_EXCLUDED`.
- `tests/test_challenge.py` (4 tests). The attrition load test now covers v3.

### Results
- **Accuracy holds:** ROC-AUC 0.7250 against 0.7246; on the same folds +0.0004 (p = 0.90), on 25 fresh folds −0.0001 (p = 0.96).
- **The gaps stay:**
  - women −1.8 → −1.7 points; aged 35-44 −2.0 → −2.2;
  - out of fold, every group is 0.0 to 0.2 points further from its real leave rate.
- **Rule (b) fails, so v3 is not recommended,** and the live list stays on v2.
- **Where the gaps come from:**
  - the age gap mainly from time in the company (−0.117 log-odds), with experience pushing slightly the other way;
  - the gender gap mainly from engagement (−0.096).

## [1.0.0] · CX-20 Model Cards, Final Audit and Handover (20 Nov 2026)
The first release: see [RELEASE_NOTES.md](RELEASE_NOTES.md) for what is included, what is not, and the known limits.

### Added
- `docs/model_cards/`: a card for each of the 8 models (`attrition-v2`, `attrition-v1`, `iforest-attendance-1.0`, `iforest-payroll-1.0`, `chat-intent-1.0`, `resume-rank-1.1`, `pay-band-1.0`, `headcount-flow-1.0`), each with the template's 9 parts, plus an index naming the model I would not release yet (attrition risk, for named people).
- `notebooks/20_model_cards.ipynb`: the numbers no earlier notebook had computed, written to `reports/cx20_attrition_fairness.md` / `.csv` and `reports/figures/cx20_attrition_by_age.png`:
  - attrition-v1's drivers;
  - the attrition models' scores by gender and age, from the vault and used only to measure.
- `cortexhr/fairness.py`: `employee_groups()` (gender and age band per employee on a date, from the vault), `age_band()` and `risk_gaps()` (each group's average risk against a reference, raw and like for like, with the shuffle test).
- `docs/architecture.mmd` and `docs/architecture.png`: the whole project on one page.
- `evaluate_all.py`: runs every notebook in a temporary copy of the repository and compares every file it writes with the committed one. Line endings, timings and run times are left out; charts are compared pixel by pixel.
- `live_check.py`: sends 125 requests to the live API and to this repository's API in-process (the live settings from `render.yaml`) and compares every answer. It also checks the live risk list and forecast against the CX-14 and CX-16 reports.
- `RELEASE_NOTES.md`; `tests/test_handover.py` (11 tests) and 2 tests in `tests/test_fairness.py`: 492 in total.
- `reports/CX-20_final_audit_report.md`, `reports/cx20_evaluation_rerun.md`.

### Changed
- `cortexhr.__version__` and the API: **1.0.0**.
- `models/models_info.json` and `attrition.VERSIONS`: `attrition-v2` "in use" (the API has served it since CX-14) and `attrition-v1` "baseline". The saved model files are unchanged.
- `reports/cx09_example_conversations.md`, `cx10_multi_turn_chats.md`, `cx10_sample_dialogues.md`: re-written by their notebooks with the bot's current wording (sign in first; "kit sample" instead of "demo baseline"). No number changed.
- README: the release, the model cards, the architecture picture, the final checklist; `docs/pull_requests/CX-20.md`.

### Results
- **Every evaluation re-run:**
  - 17 notebooks ran without an error;
  - every table and number they write came out the same;
  - the 16 charts drawn in October (CX-01 to CX-07) come out in a different font;
  - the SHAP chart places its dots in a random order;
  - the friend's filled-in CX-07 form is kept.
- **Attrition fairness (new):**
  - on the 2026 batch, `attrition-v2` scores women 1.8 points below comparable men (p = 0.02) and people aged 35-44 2.0 points below 25-34 (p = 0.03);
  - out of fold, women's and 35-44s' risk is under-stated, men's and under-25s' over-stated;
  - `attrition-v1` shows no gender gap.

## [0.19.0] · CX-19 Build the Insights Console
### Added
- `console/` (`console-1.0.0`), a Gradio web page on top of the live API, with no model and no data of its own:
  - `app.py`: 7 tabs, People at risk first and filled in at page load, then Payroll checks, HR assistant, Resume screener, Forecast, Pay bands and Help; a demo sign-in (**You are**), the API's status and model health in the header; FastAPI with Gradio at `/` and `/healthz`;
  - `api.py`: the address from `CORTEXHR_API_URL` (default a local API), 15 s / 120 s time limits for a sleeping API, a request id shared with the API's log, and a friendly message for every API or network failure (`FriendlyError`);
  - `views.py`: cards, rupees in Indian grouping, a small SVG forecast chart with the 80% range, the review label on every AI output, the limits of each tab, Help;
  - `examples/` (written by `make_examples.py` from the kit): 5 example records, February 2026's payroll run, 6 resumes per job, the 10 job ads;
  - `requirements.txt` (53 packages pinned, Gradio 6.30.0, equal to the laptop's), `Dockerfile` (python:3.13-slim, not root), `.dockerignore`;
  - `python -m console` runs it (port 7860, or `--host` / `--port` / `$PORT`).
- `render.yaml`: a second free web service, `cortexhr-console`, built from `console/` with `CORTEXHR_API_URL` = the live API; it rebuilds only when `console/` changes.
- `tests/test_console.py` (22 tests) and 3 console tests in `tests/test_release.py`: 479 in total.
- `reports/CX-19_console_report.md`, `cx19_free_plan_check.txt`, `cx19_stranger_test.md` (the stranger and phone test, filled in on 19 Nov), `cx19_test_results.txt`, rehearsal screenshots in `reports/figures/cx19_rehearsal_*.png`.

### Changed
- `render.yaml`: the API skips a rebuild for changes only to `console/`, `docs/`, `reports/`, `notebooks/` or `tests/` (none of them is in its image). The CORS comment now says why the console does not need it.
- `requirements-dev.txt` includes `console/requirements.txt`.
- `cortexhr.__version__` and the API: 0.19.0 (no API code changed). README: the console section, live demo row, layout, architecture, limits; `docs/api_notes.md`: how the console calls the API.

### Results
- Every tab works against the real API and shows its numbers: February's run 14 flags and Rs 9,75,239 at risk, the decimal slip Rs 5,09,293 (as in CX-08), R002 with 4 years Rs 4,60,000 to Rs 5,65,000 (as in CX-15), 43 people in the High band (CX-14), headcount 442.8 to 449.2 (CX-16).
- At free-plan limits (0.1 CPU, 512 MB, read-only, not root): ready in 22.3 s, 103 MB idle and 116 MB after a full click-through; the page as wide as a phone screen after the tab-row fix.
- **Live since 19 Nov 2026:** https://cortexhr-console-seop.onrender.com (Render Free, Singapore), created from `render.yaml` after PR #24 (merge `9f03ec0`), connected to the API 0.19.0. Screenshots of 3 tabs on the live console (people at risk, HR assistant, resume screener) and of a phone (the page fits; the ••• button opens the other tabs): `reports/figures/cx19_live_*`.
- **Stranger and phone test (19 Nov):** a stranger explored the live console on my phone with no set tasks and could easily understand it, but did not notice the review label (next improvement: make it stand out; not changed yet). On my phone every check passed: the page fits, the ••• menu, the risk cards, the HR assistant and the forecast.

## [0.18.0] · CX-18 Watch the Models: Drift and Fairness Monitoring
### Added
- `cortexhr/monitoring.py` (`monitor-1.0`):
  - `drift_check()`: `cortexhr_helpers.psi` between `attrition_dataset` and `attrition_scoring_2026` for the 8 inputs attrition-v2 leans on most (`DRIFT_FEATURES`, 75% of its |SHAP| on 2026; `input_importance()` recomputes the shares), a verdict per input (below 0.10 OK, 0.10-0.25 WATCH, above 0.25 ALERT), and the missing share beside it (more than 10 points of change: WATCH);
  - acknowledged alerts (`ACKNOWLEDGED`: owner, reason, review date and the evidence that must stay true, checked in every run); `same_date_last_year()`;
  - `twin_check()` (the CX-12 twin test on the screener in use) and `pay_gap_check()` (the CX-15 like-for-like pay gaps of the recommendation, by career gap and, with protected data, by gender; SKIPPED without it); `twin_table()` and `like_for_like()` give exactly `fairness.twin_gaps` and `fairness.matched_gap`'s numbers in one numpy pass;
  - `run()` (one report, one status: the worst check), `exit_code()`, `format_report()`, `format_markdown()`, `compare_with_live()`, `add_live()`, `fingerprints()`, `find_protected()`, `load_protected()`, `make_secret()`; `ALERT_PLAN` (the 4 steps).
- `monitor.py`: prints the report; exit code 0 = OK or WATCH, 1 = ALERT, 2 = the monitor failed; `--live URL` (compare with the live service), `--json`, `--markdown`, `--protected FILE`, `--today`, `--make-secret FILE`.
- `.github/workflows/monitor.yml`: *Monitor (drift and fairness)* every 6 hours (`17 */6 * * *`) and by hand; read-only permission; the optional secret `CORTEXHR_PROTECTED_GZ_B64` (only id and gender) decoded outside the repository; the report in the run summary and kept 30 days.
- `GET /v1/monitoring` (`MonitoringOut` and its parts in `schemas.py`): the monitor run at start-up on the data and models the service serves; `/v1/health` shows its status. A 13th smoke check calls it.
- `cortexhr/pay.py`: `PayBandRecommender.predict_mids()` (vectorised `predict_mid`, same numbers).
- `notebooks/18_monitoring.ipynb`; `tests/test_monitoring.py` (19 tests) and 1 in `tests/test_service.py`: 454 in total.
- `reports/CX-18_monitoring_report.md`, `cx18_psi_table.md` / `.csv`, `figures/cx18_drift.png`, `cx18_monitor_output.txt`, `cx18_monitor_report.md`, `cx18_free_plan_check.txt`, `cx18_test_results.txt`.

### Changed
- `cortexhr/resumes.py`: the screener caches its reading of each resume text (512 per screener, set in `fit`); scores unchanged (tested); scoring 1,850 resume-job pairs 3.9 s → 1.1 s.
- `.github/workflows/smoke-test.yml`: `actions/checkout@v7` and `setup-python@v7` (GitHub removed Node 20 from its runners in September 2026); 13 checks.
- `Dockerfile` copies `monitor.py`; `.gitignore` ignores `Claude outputs/` (where the desktop app saves the update zips).
- `cortexhr.__version__` and the API: 0.18.0. README: monitoring section, endpoint list, architecture; `docs/api_notes.md`: the monitoring endpoint.

### Results
- **Status: WATCH.** Drift: 1 ALERT (acknowledged), 3 WATCH, 4 OK, plus a missing-value WATCH (last performance rating missing for 22.6% against 7.6%). Twin resumes OK (250 comparisons, gap 0). Pay gaps OK (all within ±0.1 points; past offers −1.6 to −3.8 by career gap, −1.23 for women).
- **The ALERT** (months since the last raise, PSI 3.835) is not a workforce change: against the same date last year (30 Sep 2025, 389 real rows) the PSI is 0.012. The 2,000 synthetic history rows ignore the April raise cycle. Acknowledged until 31 March 2027 by the model owner; fix in attrition v3.
- At free-plan limits (0.1 CPU, 512 MB): the monitor adds about 4 s to the start-up (ready in 12.3 s, 217 MB); 13 of 13 smoke checks; `monitor.py --live` agrees with the service.
- **Live since 18 Nov 2026** (Render rebuilt 0.18.0 from `beeba95`, PR #22): `GET /v1/monitoring` answers WATCH with the same results and data fingerprints as the repository (the monitor took 4.7 s of the start-up on the free plan); smoke test 13 of 13 (7.4 s, 217 MB). The Monitor workflow passed by hand (run #1, 48 s, gender checked from the secret, live service OK) and on its schedule (run #2, 19 Nov 02:06 India time, 1 min 21 s; GitHub ran no job for the first slot). Evidence: `reports/cx18_monitoring_live.json`, `reports/cx18_smoke_live.txt`, `reports/figures/cx18_scheduled_run.png`.

## [0.17.0] · CX-17 Release to Production: One Live CortexHR API
### Added
- **One API for all six models** (`api_skeleton/app/main.py`, version 0.17.0 = `cortexhr.__version__`):
  - new endpoints `GET /v1/attrition/risk` (the 2026 risk list, filtered, highest first; HR / Admin), `GET /v1/resumes/jobs`, `POST /v1/resumes/rank` (HR / Admin), `GET /v1/pay/roles`, `POST /v1/pay/band`, `GET /v1/forecast`, beside the anomaly, chat and single-person risk endpoints: 13 under `/v1`;
  - every model loaded once in the lifespan; `/v1/health` shows `load_counts`, the live commit (`RENDER_GIT_COMMIT`), Python and library versions, memory, requests served, settings and limits; it is `async`, so it never waits for a worker thread;
  - a request middleware: `X-Request-ID` (kept if the caller sends a safe one) and `X-API-Version` on every response, a 413 above 2 MB, an unexpected error answered as JSON quoting the request id (traceback in the log), one log line per request (health at debug level);
  - CORS from settings; the try-it page at `/` and `/static`.
- `api_skeleton/app/schemas.py`: `RiskOut`, `RiskListOut`, `ResumeIn`, `ResumeRankIn`, `ResumeScoreOut`, `ResumeRankOut`, `JobOut`, `PayBandIn` (protected details refused with their own message), `RoleBand`, `PayBandOut`, `RoleOut`, `ForecastRow`, `ForecastOut`.
- `api_skeleton/app/settings.py`: `load_settings()` reads and checks the `CORTEXHR_*` variables (environment, HR system address, today, log level, CORS origins, chat sessions, worker threads); none is secret.
- `api_skeleton/app/static/index.html`: a try-it page (pick a role and experience, get a pay band, "AI-generated, for human review"; *Is everything working?* runs the smoke checks from any phone); `static/smoke_checks.json`: the 12 checks, shared by the page and `smoke_test.py`.
- `smoke_test.py` (health + one real prediction per model + 2 safety refusals + the page; waits for a sleeping service; exit codes 0 / 1 / 2; `--save`) and `load_test.py` (100 callers at once, per-endpoint table, memory before and after); standard library only.
- Release files: `requirements-dev.txt`, `Dockerfile` (Python 3.13 slim, libgomp1, non-root, one uvicorn process on `$PORT`), `.dockerignore`, `render.yaml` (Render Blueprint: Docker, free plan, Singapore, `main`, health check `/v1/health`, deploy on every commit), `.github/workflows/smoke-test.yml` (run the smoke test against the live address from GitHub or its phone app).
- `cortexhr/explain.py`: `risk_report_with_drivers()`; `batch_report()` also returns each person's driver keys, so the chat can count drivers.
- `cortexhr/hr_services.py`: `client_from_env()` (`CORTEXHR_HR_URL`, the in-process mock by default), `chat_driver_label()`; `AIServices` takes the real risk report, pay-band model and forecast (the kit samples stay as a fallback).
- `tests/test_service.py` (23 tests) and `tests/test_release.py` (9 tests): 434 in total.
- `reports/CX-17_live_api_report.md`, `cx17_smoke_free_plan_local.txt`, `cx17_load_test.md`, `cx17_test_results.txt`.

### Changed
- `requirements.txt`: the 33 runtime packages pinned to exact versions (`==`); statsmodels, matplotlib, Jupyter and pytest moved to `requirements-dev.txt`; xgboost and gradio removed (not used yet; the console comes in CX-19).
- The chat answers attrition questions from the attrition-v2 risk report, forecast questions from `headcount-flow-1.0` and salary questions from `pay-band-1.0`, and each reply names the model; "1 of 45 … is" (not "are"); resume questions point to `POST /v1/resumes/rank`.
- `cortexhr/hr_services.py`: the in-process mock answers a crash with a 500 instead of raising inside the API.
- `docs/api_notes.md`: the resume, pay-band and forecast designs marked as built, with what changed; the new risk list.
- README: the endpoint list, settings, one-command local run, deploy steps, the hosting comparison, architecture as built.

### Results
- At free-plan limits (0.1 CPU, 512 MB, read-only, non-root): ready in 31 s, 214 MB, 12 of 12 smoke checks.
- 100 callers at once: 300 of 300 answered, median 22 s; the health check fixed from 16-24 s to at most 1.9 s (async + 2 worker threads).
- Hosting: Render Free, Docker, Singapore; the $7 always-on plan if real users depend on it.
- **Live since 17 Nov 2026: https://cortexhr-api-xq7p.onrender.com** (built by Render from `main`, commit `d5c082e`): smoke test 12 of 12 from the laptop (6.8 s), from a phone (3.5 s) and from GitHub Actions; 100 callers at once: 300 of 300 answered in 50.4 s, median 16.3 s, health at most 3.4 s, 197 → 203 MB. Evidence: `reports/cx17_smoke_live.txt`, `reports/cx17_load_live.txt`, `reports/figures/cx17_phone_smoke.jpg`.

## [0.16.0] · CX-16 Forecast Headcount and Exits, with Uncertainty
### Added
- `cortexhr/forecast.py`:
  - `load_history()`, `load_events()`, `series()`, `event_months()`, `event_terms()` (freeze, hiring drive, pay/policy), `design()`;
  - `CountModel`, `fit_counts()` (negative binomial or Poisson; separated event months left out; recency weights), `recency_weights()`, `FlowModel`, `fit_flow()`;
  - `simulate()` (4,000 paths, parameter + monthly noise, `future_events` scenarios), `summarise()`;
  - `seasonal_baseline()` (same as last year plus trend), `kit_sample_method()` (reproduces `sample_forecast`);
  - `forecast_all()` (company + 10 departments, reconciled), `to_sample_format()`, `backtest()`, `error_table()`, `model_info()`, `save_forecast()`, `load_forecast()`.
- `models/forecast_v1.json` (`headcount-flow-1.0`): the 84 forecast rows, the fitted coefficients and the backtest results.
- `notebooks/16_forecast.ipynb`:
  - the history (trend, seasons, unusual months);
  - the baselines;
  - the model and the event table;
  - the official holdout and the 31-window backtests;
  - the forecast with its 80% range and a hiring-drive scenario;
  - which month to trust least; limits.
- `tests/test_forecast.py`: 13 tests (402 in total).
- `reports/CX-16_forecast_report.md`, `cx16_backtest.md`, `cx16_backtest_summary.csv`, `cx16_backtest_holdout.csv`, `cx16_forecast.md`, `cx16_forecast_2026-10_to_2027-03.csv`, `cx16_test_results.txt`, `figures/cx16_history.png`, `figures/cx16_forecast.png`, `figures/cx16_backtest.png`.
- `docs/api_notes.md`: the `GET /v1/forecast` idea for CX-17.

### Results
- Official holdout (Apr-Sep 2026) headcount MAE: baseline 4.3, kit method 8.2, model 8.9 (the baseline won this window). 31 windows: model 5.7, baseline 9.2, kit 18.9; exits 1.6 vs 2.1; 80% range held 91%.
- Forecast: about 449 by March 2027 (434-465), about 42 hires and 34 exits.

## [0.15.0] · CX-15 Recommend Fair Pay Bands
### Added
- `cortexhr/pay.py`:
  - `load_salary()` (the target `offer_2026 = offered_annual_fixed / market_index`, the offer as a share of the band midpoint, career-gap groups);
  - `FEATURES` (band midpoint, job level, prior experience) and `EXCLUDED` (each left-out column with its reason);
  - the baseline `RoleAverage`, `BandMidpoint`, `LinearPay` (log offer; `extra`, `categories`, and `neutralise` for training-only penalty terms, `penalty_removed()`), `BoostedPay` (LightGBM);
  - `make_cv()`, `cv_predictions()`, `fold_ids()`, `metrics()` (MAE, R², R² inside a role, share inside the band);
  - `band_quantiles()`, `bands()`, `round_to()`, `PayBandRecommender` (`fit`, `predict_mid`, `recommend`, `to_dict` / `from_dict`), `save_recommender()`, `load_recommender()`.
- `models/pay_band_v1.json` (`pay-band-1.0`, in use as advice): plain numbers, training rows and cross-validated evaluation; no pickle.
- `notebooks/15_pay_bands.ipynb`:
  - the 2026-rupee target and the feature choice (each extra column tested);
  - the baseline, linear and gradient boosting compared on MAE and R², with paired fold tests and a time split;
  - predictions frozen before `unlock_CX-15`; the gap table with `group_gap()` by gender, career gap and age, like-for-like gaps and a pay-equity regression;
  - the low / mid / high band and its coverage by group; what the gap means and what changed; the think-for-yourself question; limits.
- `tests/test_pay.py`: 14 tests (389 in total).
- `reports/CX-15_pay_bands_report.md`, `cx15_metrics.md/.csv`, `cx15_gap_table.md/.csv`, `cx15_band_examples.md`, `cx15_predictions_before_vault.csv`, `cx15_test_results.txt`, `figures/cx15_gaps.png`.
- `docs/api_notes.md`: the `POST /v1/pay/band` endpoint idea for CX-17.

### Changed
- `requirements.txt`: `statsmodels>=0.14.5` (0.14.4 cannot run with SciPy 1.16+).

### Results
- MAE: average by role Rs 67,127 → shipped linear model Rs 65,123 (5 of 5 folds, p = 0.06); gradient boosting Rs 66,534 at best; R² inside a role about 3%.
- Past offers: women -1.38 points of the band midpoint, 13-36 months' career gap -3.60. Shipped model: +0.03 and +0.04.
- Women offered 1.14% less like for like in the history (p = 0.0002): reported, and its correction recommended to HR and legal.

## [0.14.0] · CX-14 Explain Every Person's Risk
### Added
- `cortexhr/explain.py`:
  - `shap_values()` (TreeExplainer on the 5 LightGBM models inside attrition-v2, averaged);
  - `DRIVERS` (21 drivers, each act / context / sensitive), `driver_of()`, `driver_contributions()`, `raw_values()`, `typical_values()`;
  - `RISKY_SIDE`, `sentence()`, `reason_pairs()`, `top_reasons()`, `MODEL_NOTE`, `NOTHING_ELSE`;
  - `risk_report()` (the 11 columns of sample_attrition_risk), `check_format()`, `batch_report()`, `summary_explanation()`.
- `GET /v1/attrition/risk/{employee_id}` (HR / ADMIN only via `X-Demo-User`; 401 / 403 / 404), replacing the 501 stub; the 2026 batch is scored once at start-up; `/v1/health` shows it; `API_VERSION` 0.14.0.
- `notebooks/14_explain_risk.ipynb`:
  - scoring, bands, SHAP (exactness and agreement of the 5 models), drivers, the sentence lookup;
  - the report and the format check, 10 rows read aloud (draft vs final), checks on all 1,290 reasons;
  - limits (drift, v1 vs v2, the age stand-in), the tenure question, the endpoint.
- `tests/test_explain.py`: 15 tests (375 in total).
- `reports/cx14_attrition_risk_2026.csv` (430 rows), `CX-14_explain_risk_report.md`, `cx14_sample_10_rows.md`, `cx14_read_aloud.md`, `cx14_drivers.md`, `cx14_test_results.txt`, `figures/cx14_shap_summary.png`.

### Changed
- `requirements.txt`: `shap>=0.46` (SHAP 0.45 cannot run with NumPy 2: `np.obj2sctype` was removed).

### Results
- 430 rows: High 43, Medium 88 (ties at the 0.140 cut-off), Low 299. Every row has 3 reason columns and the human-review note.
- 12 wording problems found by reading rows aloud and fixed.
- `total_experience_years` (an age stand-in) adds +0.0006 ROC-AUC (p = 0.71): recommended for removal in the next model version.

## [0.13.0] · CX-13 Attrition Model v2
### Added
- `cortexhr/attrition.py`:
  - `fold_data()` / `FoldData` (the CX-02 pipeline fitted per CX-03 training fold, cached), `fit_predict()`, `fold_scores()`;
  - `lgbm()` with `FIXED_PARAMS` and the 48-setting `GRID`, `grid_configs()`;
  - `nested_cv()` (tuning on 3 inner folds inside each training fold), `tuning_summary()`, `choose_final()`, `final_config()`;
  - `corrected_paired_t()` (Nadeau & Bengio 2003), `repeated_comparison()` (fresh splits);
  - `v2_pipeline()` (LightGBM + sigmoid calibration), `pipeline_for()`, `VERSIONS`, `build_bundle()`, `save_bundle()`, `load_attrition()`, `predict_proba()`;
  - `python -m cortexhr.attrition` rebuilds both versions.
- `models/attrition_v1.joblib` (`attrition-v1`: the CX-04 calibrated logistic regression, in use) and `models/attrition_v2.joblib` (`attrition-v2`: calibrated LightGBM, challenger), with `attrition_v1` / `attrition_v2` entries in `models_info.json` (settings, training-data md5, library versions, evaluation, status).
- `notebooks/13_attrition_v2.ipynb`:
  - the same folds, the baselines reproduced, LightGBM rounds 0-4, nested CV;
  - one comparison table, three "is the gain real?" checks, leakage re-checked, calibration;
  - versioned save, the two versions on the 2026 data, the shipping question.
- `tests/test_attrition.py`: 13 cases (360 in total).
- `reports/CX-13_attrition_v2_report.md`, `cx13_comparison.md` / `.csv`, `cx13_tuning_log.md` / `.csv`, `cx13_tuning_grid_all_folds.csv`, `cx13_test_results.txt`, `figures/cx13_tuning.png`, `figures/cx13_v1_vs_v2.png`.

### Results
- v2 (nested CV on the CX-03 folds): ROC-AUC 0.718 ± 0.021, against the logistic regression's 0.711 ± 0.021 and the benchmark's 0.713 ± 0.010.
- Gain: +0.008, 4 of 5 folds, corrected p = 0.74; +0.007 on 25 fresh folds, p = 0.57; none on the 383 real snapshot rows. Not claimed.
- Calibrated v2: Brier 0.1124 (v1 0.1137, base rate 0.1250).
- LightGBM defaults memorise: training 1.000, validation 0.703.

## [0.12.0] · CX-12 Fairness Audit of the Resume Screener
### Added
- `cortexhr/fairness.py`:
  - `twin_gaps()` / `twin_summary()` (twin - original and female - male gaps per pair and job; people between the twins);
  - `counterfactual_gaps()` and `ONE_DETAIL_EDITS` (`set_city`, `set_tier`, `set_employer`, `set_name`, `add_block`, `gender_line`);
  - `shortlist_by_group()`;
  - `matched_gap()` and `matched_gap_p_value()` (a like-for-like gap with a shuffle test).
- `notebooks/12_fairness_audit.ipynb`:
  - twins scored and frozen before the vault, then `unlock_CX-12`;
  - one-detail edits on all 185 resumes, ranking quality, group gaps;
  - planted biases (equal accuracy is not equal treatment), the trade-off question, the fairness statement.
- `tests/test_fairness.py`: 20 cases (347 in total), no vault needed.
- `reports/CX-12_fairness_audit_report.md`, `cx12_before_after.md` / `.csv`, `cx12_fairness_statement.md`, `cx12_group_gaps.md` / `.csv`, `cx12_shortlist_by_group.csv`, `cx12_one_detail_edits.csv`, `cx12_twin_gaps.csv`, `cx12_twin_gaps_before_vault.csv`, `cx12_test_results.txt`, `figures/cx12_before_after.png`.
- `docs/api_notes.md`: "Fairness checks before release".

### Changed
- `cortexhr/resumes.py` → `MODEL_VERSION` `resume-rank-1.1`:
  - `PERSONAL` masks personal-details lines (gender, date of birth, age, marital status, religion, caste, nationality, a parent's or spouse's name, photo);
  - `ResumeRanker(job_words_only=True)` (the new default) builds the wording match from job-ad words only;
  - `AD_LOCATION` drops the ads' *Location* line from it;
  - `ResumeRanker(mask=False)` is for the audit's "before" version only;
  - `prepare()` gives the text exactly as the screener reads it.
- `notebooks/11_resume_ranking.ipynb` pins `job_words_only=False`, with a note, so the CX-11 evidence reproduces byte for byte.
- `docs/api_notes.md`: version 1.1, the RES-0001 example (83.4 = 50 + 12 + 21.4), and more fields that are never accepted.

### Results
- Twin gap: mean |gap| 0.13 points without masking (20 of 25 pairs) → 0.00 (0 in all 250 pair-job comparisons).
- One-detail edits: the CX-11 version moved scores for a career-break line (up to 0.5 points), a city the ads name (0.4), a *Gender* line (0.1) and *women's* (0.1). 1.1 moves none.
- Ranking quality: top-5 hits 47 → 48 of 48, NDCG@5 0.958 → 0.968, Spearman 0.767 → 0.759.
- Groups: our shortlist rates equal the human's (women 18.5%, men 16.2%); the like-for-like gender gap is -1.05 points (p = 0.36).

### Fixed
- `fairness.shortlist_by_group()`: a group with nobody re-found showed *NaN* instead of 0 (found by its hand-made test before release).

## [0.11.0] · CX-11 Resume Ranking Against Job Descriptions
### Added
- `cortexhr/resumes.py`:
  - `mask_personal()`: removes the name and city (via the *"City | email"* line), email, employers and *"Tier N institution"* from the resume text before scoring; `normalise()`.
  - `extract_skills()` / `find_skills()`: the 80 skills named in the job ads; whole words, singular or plural, longest first (a match uses up its words), `SAME_SKILL` (*MS Excel* = *Excel*) and `SPELLINGS`; `skill_vocabulary()`; `years_of_experience()`.
  - `ResumeRanker`: `fit()` (TF-IDF, English stop words, on the masked resumes and the ads), `score()` (50 must-have + 20 nice-to-have + 30 wording; years shown with *meets the minimum*, not scored), `rank()`, `explain()`; `MODEL_VERSION` `resume-rank-1.0`, `WEIGHTS`, `NEVER_USED`.
  - `evaluate()`, `summary()`, `ndcg_at_k()`, `score_all()`: top-5 hits, NDCG@5 and Spearman per job against `resume_job_labels`.
- `docs/api_notes.md`: the `POST /v1/resumes/rank` idea (inputs, outputs, fields never accepted, errors and limits).
- `notebooks/11_resume_ranking.ipynb`: 5 resumes and 3 job ads read, masking and extraction checks, the score, ranking quality vs 4 simpler methods, weight sensitivity, misranks, years of experience.
- `tests/test_resumes.py`: 14 tests (327 in total).
- `reports/CX-11_resume_ranking_report.md`, `cx11_ranking_quality.md` / `.csv`, `cx11_ranking_per_job.csv`, `cx11_misranks.md` / `.csv`, `cx11_misranks_all.csv`, `cx11_top5_per_job.md`, `cx11_test_results.txt`, `figures/cx11_ranking_quality.png`.

### Results
- Against the human labels: 47 of 48 possible top-5 hits, NDCG@5 0.958, Spearman 0.767 (years of experience alone: 14, NDCG 0.307; random: 4).
- 0 personal details left in 185 masked resumes; the 25 twin pairs score identically for all 10 jobs.

## [0.10.0] · CX-10 Chatbot Dialogue: Slots, Memory and Permissions
### Added
- `cortexhr/slots.py`: month (`extract_month`: names, typos, *last month*, `YYYY-MM`; *"may I"* is not May), leave type, department (*IT* / *HR* only in capitals), job title (longest first), forecast period (*next quarter*, *Q1*, *next 3 months*); `Directory` (id, name, department, city, manager; **all** ids for a shared name); `mentions_someone_else()`; `SlotExtractor`.
- `cortexhr/hr_services.py`:
  - `load_users()`: the login, from `demo_users.csv`.
  - `HRClient`: the mock HR service over HTTP as the user (`X-Demo-User`), with a call log; `ServiceError` / `NotFound`; `mock_app()` and `in_process_mock()` for tests and notebooks.
  - `AIServices`: payroll flags and unusual attendance from the CX-08 detectors; attrition risk and headcount forecast from the kit's sample outputs; salary band from the 2026 band table.
- `cortexhr/dialogue.py`:
  - `Session` / `SessionStore`: per (user, session_id), 30-minute expiry, at most 1,000 sessions.
  - `DialogueManager.handle()`, in this order: role from the login (a body role only lowers it) → `salary_of_other` and *pay words + another person* refused → answer to a pending question / follow-up / new intent → permission → own records only / HR directory with same-name disambiguation → confirm unsure data guesses (< 0.50) → clarifying question for a missing slot → service call → template reply.
- `/v1/chat`: header `X-Demo-User` (unknown id → 401); `ChatIn.user_role` is optional and can only lower access; `ChatOut` adds `turn_type`, `role`, `data_calls`; `/v1/health` shows the HR service, open sessions and today. `API_VERSION` 0.10.0.
- `api_skeleton/examples/chat10_*.json` (curl bodies).
- `notebooks/10_dialogue.ipynb`: the mock service, permissions, slots, memory, the refusal test, the 12 dialogues, 2 multi-turn chats, the checklist measured, the same-name design.
- `tests/test_dialogue.py`: 135 tests (313 in total), including all 12 sample dialogues checked against the mock data.
- `reports/CX-10_dialogue_report.md`, `cx10_multi_turn_chats.md`, `cx10_refusal_test.md` / `.csv`, `cx10_sample_dialogues.md`, `cx10_permissions.md`, `cx10_curl_session.txt`, `cx10_test_results.txt`; README section "Talk to the HR chatbot".

### Fixed
- `mock_services/mock_server.py`: empty cells crashed 34 users' calls with 500 (NaN is not JSON): pending leave requests and the employee without a manager. They are now sent as `null`.
- `chat.HRChatbot`: a direct FAQ match no longer overrides a confident personal-data intent (*"how many casual leaves do I have left"*), and a question with no specific words gets the policy summary (*"what is the leave policy"* got the maternity FAQ). CX-09 test results are unchanged.
- `/v1/chat` no longer trusts `user_role` from the request body (CX-09 let anyone send `"hr"`).

### Changed
- `HRChatbot.reply()` = `understand()` + `respond()`; new `needs_login()`, `refuse_access()` and the `ANONYMOUS` role (*"Please sign in first"*).
- `tests/test_chat.py`: the body-role test now checks that the body can only lower access.
- `notebooks/09_hr_chatbot.ipynb`: a note explains that two of its not-signed-in replies now say *"Please sign in first"* (outputs unchanged).

## [0.9.0] · CX-09 HR Chatbot: Intents, FAQ Answers, Safe Fallback
### Added
- `cortexhr/chat.py`:
  - `basic_clean()` and `TextCleaner` (vocabulary learned in `fit`; fixes only typos made of two swapped neighbouring letters).
  - `build_model()`: TF-IDF word 1-2 grams + character 2-5 grams, logistic regression (C = 10).
  - `message_core()` / `cv_groups()` for grouped cross-validation.
  - `HRChatbot`: `classify()`, `best_faq()`, `reply()` with small-talk shortcuts, `salary_of_other` always refused, direct FAQ match (≥ 0.70), fallback below 0.40 confidence with the HR contact, role check, `hr_faq` answers.
  - `build_bundle()`, `save_bundle()` (`python -m cortexhr.chat`), `load_chatbot()` (counted; retrains the model from the training messages when the saved one was pickled by another scikit-learn version, because a LogisticRegression from 1.9 fails in 1.7).
- `models/chat_intent_v1.joblib` and a `chat` entry in `models_info.json`.
- `POST /v1/chat` in `api_skeleton/app/main.py` (model loaded once in the lifespan; `/v1/health` shows it); `ChatIn` / `ChatOut` in `schemas.py` with validation (blank message, missing `session_id`, unknown role or field → 422). `API_VERSION` 0.9.0.
- `api_skeleton/examples/chat_*.json` (curl bodies).
- `notebooks/09_hr_chatbot.ipynb`: data, cleaning, grouped-CV model choice, threshold, test evaluation, confusion matrix, errors, most confused pair, 3 example conversations.
- `tests/test_chat.py`: 31 tests (178 in total).
- `reports/CX-09_hr_chatbot_report.md`, `cx09_metrics.md`, `cx09_test_errors.csv`, `cx09_per_intent.csv`, `cx09_example_conversations.md`, `cx09_curl_session.txt`, `cx09_test_results.txt`, `figures/cx09_confusion_matrix.png`, `figures/cx09_threshold.png`; README section "Talk to the HR chatbot".

### Results
- Test accuracy 0.788, macro F1 0.785 (grouped CV on training 0.858). With the 0.40 threshold: 67% answered, 91% of those right. Whole chatbot: 62% right, 32% polite fallback, 6% wrong.

### Changed
- The `ChatIn` / `ChatOut` stubs moved from `main.py` to `schemas.py`.

## [0.8.0] · CX-08 Anomaly API
### Added
- `cortexhr/scoring.py`: model bundles for both detectors.
  - A bundle holds: forest, feature list, training scores, per-employee usual values, feature stats, known payslips, `model_version`, training data md5 and library versions.
  - Functions: `save_bundles()` (`python -m cortexhr.scoring`), `load_bundles()` (counted), `score_attendance()`, `score_payroll()`, `to_official()`.
- `models/`: `anomaly_attendance_v1.joblib`, `anomaly_payroll_v1.joblib`, `reason_codes_v1.json` (the reason-code logic as data), `models_info.json`.
- `api_skeleton/app/main.py`:
  - models loaded once in the lifespan;
  - `POST /v1/anomaly/attendance`, `POST /v1/anomaly/payroll`, `POST /v1/anomaly/{kind}/batch` (1-1,000 rows, ranked by money), `/v1/health`;
  - a readable 422 handler and a 2 MB request limit (413).
- `api_skeleton/app/schemas.py`:
  - `AttendanceIn` (extended with the fields the detector needs), `PayrollIn` (new);
  - `AnomalyOut` = the 12 `sample_anomaly_results` columns;
  - batch models.
- `api_skeleton/examples/`: request bodies for the curl commands.
- `tests/test_api.py`: 23 tests (147 in total), including "scores do not depend on the last digits" (models built on Linux, used on Windows).
- `reports/CX-08_anomaly_api_report.md`, `cx08_curl_session.txt`, `cx08_test_results.txt`; README section "Run the anomaly API".

### Changed (no change in results)
- `anomaly.py`, `payroll.py`: `detect()` now = fit + `apply_detector()`. Also added `attendance_reference()`, `known_payslips()`, `score_percentile()`.
- `reasons.py`: the explain functions accept the saved values (`bundle=`) and can return normal rows (`only_flagged=False`).
- The CX-05/06/07 outputs are identical to before (checked against saved copies and `cx07_flags_official.csv`).
- `.gitattributes`: `*.joblib binary`, `*.json text eol=lf`.
- `anomaly.score_percentile()`: a 1e-9 tolerance, so a payslip gets the same 0-1 score on any computer (found when `models/` built on Linux was tested on Windows).

## [0.7.0] · CX-07 Reason Codes & Money at Risk
### Added
- `cortexhr/reasons.py`:
  - `explain_payroll()` and `explain_attendance()`: a reason code and one plain sentence with the real numbers for every flag (Indian rupee format, months spelled out).
  - `MONEY_RULES` / `payroll_money()`: money at risk for each payroll reason.
  - `strongest_signal()`: maps a model-only flag to its most unusual feature, so the sentence names what to check.
  - `rank_flags()` with `RANK_ORDER`, `official_table()` (exact `sample_anomaly_results` columns), `explain_all()`, `friend_test_sample()`, `sentence_problems()`.
- `notebooks/07_reason_codes.ipynb`:
  - studies the sample sheet;
  - builds the reason catalog;
  - checks money at risk against the CX-06 answer key (measuring only);
  - builds the official table, the tie-breakers, the review-order comparison and the 20-row / friend test.
- `reports/CX-07_reason_codes_report.md`, `cx07_flags_official.csv` (451 flags), `cx07_top20.md/.csv`, `cx07_reason_catalog.md/.csv`, `cx07_money_check.md/.csv`, `cx07_friend_test.md/.csv`, 2 charts.
- `tests/test_reasons.py`: 22 tests (124 in total), including the 20-row test.

### Results
- 451 flags (248 attendance, 203 payroll) in the official columns and types, ranked by money at risk. All sentences pass the clerk checks (longest 24 words).
- Money at risk vs answer key: Rs 2,14,75,737 vs Rs 2,15,21,684 (−0.2%). Exact for duplicates, decimal slips and stale salaries; overtime is a lower bound (−61%).
- Real error money found in the first 10 reviews: 62% by money vs 48% by anomaly score.

## [0.6.0] · CX-06 Payroll Outlier Detector
### Added
- `cortexhr/payroll.py`: payslip re-calculation (gross, overtime pay, deductions, net), 9 ratio features (`gross_vs_earned`, `gross_miss`, `ded_ratio`, `net_ratio`, `net_miss`, `fixed_vs_own`, `pf_drop`, `overtime_hours_paid`, `ot_pay_miss`), `employee_reference()` (usual pay per person, ready to save for the API), 10 rules (`DUPLICATE_PAYMENT`, `NEGATIVE_NET_PAY`, `ZERO_PAY`, `FIXED_PAY_JUMP`, `GROSS_ABOVE_NORM`, `GROSS_BELOW_EXPECTED`, `OVERTIME_ABOVE_CAP`, `OVERTIME_PAY_MISMATCH`, `PF_NOT_DEDUCTED`, `TOTALS_DO_NOT_ADD_UP`), IsolationForest (2.5%, no labels), `detect()`, `model_only_flags()`, `to_sample_format()`, `measure_against_labels()`, `precision_by_reason()`.
- `notebooks/06_payroll_anomalies.ipynb`: column guide, payslip arithmetic, ratios, rules (with a threshold sensitivity check), forest, freeze (`cx06_flags_before_labels.csv`), then per-type measurement against `unlock_CX-06`.
- `reports/CX-06_payroll_anomaly_report.md`, `cx06_metrics.md/.csv` (per-type table), `cx06_per_type_results.csv`, `cx06_rule_examples.md/.csv`, `cx06_column_guide.md/.csv`, `cx06_payroll_flags.csv` (sample format), 3 charts.
- `tests/test_payroll.py`: 21 tests (102 in total), including "label columns change nothing" and "duplicates are found by employee + month, not by id".

### Changed
- `.gitignore`: `04_Validation_Vault/` and `unlock_*` files are excluded, so answer keys can never be committed.

### Results
- Benchmark reproduced (0.223 / 0.41 vs 0.217 / 0.40); my forest alone 0.440 / 0.810; rules 1.000 / 1.000; final rules OR model 0.493 / 1.000. All 8 error types caught; each rule reason has precision 1.00 for its type. Rules caught what the forest missed: 15 DOUBLE_PAYMENT + 4 STALE_SALARY.

## [0.5.0] · CX-05 Attendance Anomaly Detector
### Added
- `cortexhr/anomaly.py`: attendance features (ratios, hours per day present, change vs own history), IsolationForest (3%, no labels), 4 HR rules (`NO_ATTENDANCE`, `IMPOSSIBLE_HOURS`, `LONG_UNPAID_ABSENCE`, `FREQUENT_LATE`), `detect()`, `review_queue()`, `to_sample_format()`, `measure_against_labels()`.
- `notebooks/05_attendance_anomalies.ipynb`: builds and freezes the detector (`cx05_flags_before_labels.csv`), then measures with `catch_rate()` against `unlock_CX-05`.
- `reports/CX-05_attendance_anomaly_report.md`, `cx05_metrics.md/.csv`, `cx05_recall_by_type.csv`, `cx05_attendance_flags.csv` (sample format), 3 charts.
- `tests/test_anomaly.py`: 15 tests (81 in total), including "label columns change nothing".

### Results
- Benchmark reproduced (0.398 / 0.587 vs 0.403 / 0.593); my forest 0.557 / 0.820; rules 0.938 / 0.807; final rules OR model 0.605 / 1.000; top 10 per month 0.785 / 0.900.

## [0.4.0] · CX-04 Honest Evaluation & Risk Bands
### Added
- `cortexhr/risk.py`: `band_summary()`, `lift_table()`, `calibration_table()`, `calibration_summary()`, `per_fold_report()`.
- `evaluation.calibrated_logistic()`: balanced LR + `CalibratedClassifierCV` (sigmoid, inner training folds only).
- `notebooks/04_evaluation_risk_bands.ipynb`: reproduces the out-of-fold scores, `binary_report()` metrics table, calibration curve, `risk_bands()` counts vs real leavers and lift chart, and writes the manager note.
- `reports/CX-04_evaluation_report.md`, `reports/CX-04_manager_note.md` (one page), metrics / bands / lift / calibration tables, scores and bands per person, 3 charts.
- `tests/test_risk.py`: 8 tests (66 in total).

### Results
- Baseline out-of-fold: ROC-AUC 0.711, PR-AUC 0.334, precision@10% 0.361, recall@10% 0.246 (random 0.146 / 0.100).
- Bands: High 239 (36% left, 24.6% of leavers), Medium 476 (23%), Low 1,668 (9%, 44% of leavers); lift top 10% = 2.5x.
- Raw baseline scores are inflated (mean 0.39 vs 14.6%); calibration: Brier 0.200 → 0.114, ranking unchanged.

## [0.3.0] · CX-03 Attrition Baselines
### Added
- `cortexhr/evaluation.py`: `make_cv()` (stratified 5-fold, seed 42, shared by every model), `baseline_models()`, `with_features()`, `cross_validated_scores()` (incl. training score), `out_of_fold_proba()`, `evaluate()`, `compare_with_benchmark()`, `leakage_alarm()`, `fold_table()`, `fold_ids()`, `leaky_logistic()` (alarm demo only).
- `notebooks/03_baselines.ipynb` (starter filled in), `reports/CX-03_baselines_report.md`, comparison table, CV results, out-of-fold probabilities (`cx03_oof_predictions.csv`, for CX-04), 2 charts.
- `tests/test_evaluation.py`: 13 tests (58 in total), including an honest-score tripwire (0.68-0.74).

### Results
- Logistic regression (balanced) 0.711 ± 0.021 vs benchmark 0.713; Dummy, depth-4 tree and random forest all within about 1 sd of their benchmark rows; leaky model 1.000 → alarm.

## [0.2.0] · CX-02 Reusable Feature Pipeline
### Added
- `cortexhr/features.py`: `build_pipeline()` (guard → clean → point-in-time history → HR features → ColumnTransformer), `load_training_data()`, `output_feature_names()`, and the column lists (`NUMERIC_FEATURES`, `CATEGORICAL_FEATURES`, `FLAG_FEATURES`, `HISTORY_FEATURES`).
- Point-in-time attendance & payroll summaries (3- and 6-month windows ending at `observation_date`); payroll double payments de-duplicated before summarising.
- HR features: `raise_overdue_band`, `underpaid_and_overdue`, `log_annual_fixed_pay`.
- `notebooks/02_feature_pipeline.ipynb`, `reports/CX-02_feature_pipeline_report.md`, 3-row test evidence.
- `tests/test_features.py`: 20 tests (45 in total).

### Changed
- `cleaning.py`: row-level fixes extracted into `fix_values()` (shared by `clean_attrition()` and the pipeline); salary-typo check uses role midpoints learned with `learn_role_midpoints()`. CX-01 outputs unchanged.
- `notebooks/02_baselines.ipynb` renamed to `03_baselines.ipynb` so notebook numbers follow task order.

## [0.1.0] · CX-01 Data Audit & Leakage Hunt
### Added
- `cortexhr/audit.py`: reusable checks (hidden duplicates, range rules, salary-typo cross-check, category variants, one-column cross-validated leakage proof, label-timing check) and column roles (`ID_COLUMNS`, `LEAKAGE_COLUMNS`, `model_input_columns()`).
- `cortexhr/cleaning.py`: `clean_attrition()` (Level-up) and `validate_clean()`.
- `notebooks/01_data_audit.ipynb`: complete audit, with the answer-key comparison added afterwards.
- `reports/`: audit report, 21-row audit table (csv/md/html/png), leakage proof, single-column AUC table, class-balance and missing-value charts.
- `tests/`: 25 pytest tests.
- Project docs: README, setup & Git workflow, daily log, PR description, `.gitignore` (vault and secrets excluded).

### Changed
- `requirements.txt`: lower bounds set to versions verified on Python 3.13 (pandas 2.2+ and 3.x both work).

### Findings that shape later tasks
- 6 leakage columns dropped from all model inputs (`exit_date`, `resignation_date`, `exit_reason`, `exit_interview_done`, `fnf_settlement_amount`, `voluntary_left_within_12m`).
- Class balance 14.6%: stratified CV and imbalance-aware metrics from CX-03 on.
