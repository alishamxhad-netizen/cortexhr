# CortexHR v1.0.0 · Release notes (20 Nov 2026)

CortexHR is the AI layer of *Aura Workforce* for Zenith Nova Technologies (a fictional company: **every person and number here is fictional training data**). v1.0.0 is the first release: all twenty tasks, CX-01 to CX-20, live, documented and monitored.

| | |
|---|---|
| **Live API** | https://cortexhr-api-xq7p.onrender.com (documentation at [`/docs`](https://cortexhr-api-xq7p.onrender.com/docs)) |
| **Insights Console** | https://cortexhr-console-seop.onrender.com |
| **Monitoring** | [`/v1/monitoring`](https://cortexhr-api-xq7p.onrender.com/v1/monitoring) on the live API, plus a GitHub Actions run every 6 hours |
| **Release tag** | [`v1.0.0`](https://github.com/alishamxhad-netizen/cortexhr/releases/tag/v1.0.0) |
| **Model cards** | [`docs/model_cards/`](docs/model_cards/README.md): one per model |
| **Architecture** | [`docs/architecture.png`](docs/architecture.png) (source: [`docs/architecture.mmd`](docs/architecture.mmd)) |

## What is included

### Eight models
Every model has a card in `docs/model_cards/`.

| Model | Version | Built in | Served by | Status |
|---|---|---|---|---|
| Attrition risk, with 3 reasons a person | `attrition-v2` | CX-13, CX-14 | `GET /v1/attrition/risk` (HR and Admin only) | in use; **not recommended for decisions about named people** (see Known limits) |
| Attrition baseline | `attrition-v1` | CX-03, CX-04 | none | baseline to beat |
| Attendance anomalies | `iforest-attendance-1.0` | CX-05, CX-07, CX-08 | `POST /v1/anomaly/attendance` (+ `/batch`) | in use |
| Payroll anomalies, reason codes and money at risk | `iforest-payroll-1.0` | CX-06, CX-07, CX-08 | `POST /v1/anomaly/payroll` (+ `/batch`) | in use |
| HR assistant: intents, slots, memory and permissions | `chat-intent-1.0` | CX-09, CX-10 | `POST /v1/chat` | in use |
| Resume screener, personal details masked | `resume-rank-1.1` | CX-11, CX-12 | `POST /v1/resumes/rank` (HR and Admin only) | in use |
| Pay bands (low / mid / high), career-gap penalty removed | `pay-band-1.0` | CX-15 | `POST /v1/pay/band` | in use |
| 6-month headcount and exits forecast with 80% ranges | `headcount-flow-1.0` | CX-16 | `GET /v1/forecast` | in use |

### Everything around the models
* **The API (CX-17):** FastAPI, with 14 routes under `/v1` and every model loaded once at start-up.
  * Pydantic checks every input; bad input gets a clear 422.
  * A request id on every answer.
  * Every setting comes from an environment variable.
  * It runs as one Docker container on Render Free.
* **The monitor (`monitor-1.0`, CX-18):** drift on the attrition model's 8 most important inputs, plus the twin-resume and pay-gap fairness checks.
  * It runs at every API start-up (`GET /v1/monitoring`) and every 6 hours in GitHub Actions.
  * In GitHub Actions the gender check reads a secret; gender is never in the repository or the live service.
* **The Insights Console (`console-1.0.0`, CX-19):** a Gradio page with 7 tabs on top of the live API.
  * "AI-generated, for human review" on every AI answer.
  * A friendly message for every failure.
  * Tried by a stranger and on a phone.
* **Evidence and checks:**
  * 17 notebooks;
  * a report per task in `reports/`;
  * 492 tests (`python -m pytest`);
  * `smoke_test.py`: one real answer per model, from a laptop, a phone or GitHub Actions;
  * `live_check.py` (new): the live service against this repository, answer by answer;
  * `evaluate_all.py` (new): every notebook re-run, and what it wrote compared with the committed evidence.

## What is not included
* **No real data and no real people.** The kit's fictional data only.
* **No real sign-in.** The `X-Demo-User` header (and the console's *You are* choice) lets anyone act as any demo user. Real HR data would need real authentication.
* **No protected attribute in the repository or the live service.** Gender and age stay in the git-ignored vault and are used only to measure.
* **No automatic decisions.** Every output is a support signal for a person to review.
* **No database.** The chat's memory lives in the API process and is lost on restart. The risk list and the forecast are computed from saved files.
* **No retraining pipeline.** New data means re-running the notebooks and deploying again.
* **No always-on hosting.** The free plan sleeps after 15 idle minutes.
* **No automatic test run on GitHub.** The tests run on the developer's computer before each pull request.
* **attrition-v3,** the CX-20 Final Challenge, is on its own branch. It is not part of this release and not served.

## Known limits
* **Attrition risk (`attrition-v2`):** **as the manager, I would not release it for named employees yet.**
  * 2,000 of its 2,383 training rows are generated history.
  * It reaches only about 0.68 ROC-AUC on the 383 real rows.
  * It carries an acknowledged drift ALERT (raise timing, until 31 Mar 2027).
  * CX-20 measured that its scores leave women 1.8 points and people aged 35-44 2.0 points below comparable colleagues (like for like, p ≈ 0.02-0.03), although their real leave rates are not lower.
  * Use department totals until it has been checked against real leavers.
* **Forecast (`headcount-flow-1.0`):** it lost the official 6-month test to a simple baseline (MAE 8.9 against 4.3), although it wins over 31 windows (5.7 against 9.2). Read the 80% range, not the middle number; March 2027 is the least certain month.
* **HR assistant (`chat-intent-1.0`):** about a third of new questions get the polite fallback (test accuracy 0.788). "Is my salary paid on time" is wrongly refused. English only.
* **Resume screener (`resume-rank-1.1`):** twins and one-detail edits show no gap, but proxies such as degree names and wording are not tested. 185 resumes cannot rule out a small gap. It knows only the 80 skills in the 10 ads.
* **Pay bands (`pay-band-1.0`):**
  * It needs a 2026 band for each role.
  * It learns from past offers, whose general level still carries history's gender gap. Correcting that needs gender in training, so it is left to HR and legal.
* **Anomaly detectors:** their rules were written knowing the injected error types, and the synthetic payslips add up to the rupee, so 1.00 recall is a best case. "Usual" pay and attendance use every month on file.
* **The service:**
  * On the free plan, the first visit after a quiet spell waits for the API and the console to wake (up to about two minutes).
  * 0.1 CPU queues bursts: 100 callers at once waited a median 16 s in the CX-17 load test.
  * GitHub's schedule is best effort.
  * The monitor watches the attrition inputs, the screener and pay, not the anomaly detectors, the chat or the forecast.

## Changes since 0.19.0
* **A model card for every model,** with the kit's 9 parts.
* **Notebook 20** adds the numbers no earlier notebook had computed:
  * attrition-v1's drivers;
  * the attrition models' scores by gender and age (vault, used only to measure).
* **The registry now says what the API serves:** `attrition-v2` is "in use" (it has served the risk list since CX-14) and `attrition-v1` is "baseline". The saved model files are unchanged.
* **Every evaluation re-run** ([`reports/cx20_evaluation_rerun.md`](reports/cx20_evaluation_rerun.md)):
  * every table and every number came out the same;
  * the 16 charts drawn in October come out in a different font, and the SHAP chart places its dots in a random order;
  * the three chat example files show the bot's current wording (no number changed).
* **The architecture picture** in `docs/`.
* **`live_check.py` and `evaluate_all.py`.**
* **Version 1.0.0** for the package and the API.

## How to check this release
```powershell
python -m pytest -q                                                    # 492 tests
python smoke_test.py https://cortexhr-api-xq7p.onrender.com            # one real answer per model
python live_check.py https://cortexhr-api-xq7p.onrender.com            # the live numbers equal this repository's
python evaluate_all.py --vault <folder with the unlock_*.csv files>    # every notebook again, about 7 minutes
```

On 20 Nov 2026, against the deployed 1.0.0, the live check found **125 of 125** answers the same as this repository, including all 430 risk scores and all 84 forecast rows ([output](reports/cx20_live_check.txt)). The live smoke test passed 13 of 13 ([output](reports/cx20_smoke_live.txt)).

## Versions
* Python 3.13.
* The API's 33 packages are pinned in `requirements.txt` (pandas 3.0.6, scikit-learn 1.9.1, LightGBM 4.7.0, FastAPI 0.156.4, Pydantic 2.14.1).
* The console's 53 packages are pinned in `console/requirements.txt` (Gradio 6.30.0).
* Every model's training date, data checksum and library versions are in `models/models_info.json` and its card.

**Owner:** Shamshad Ali · 20 Nov 2026
