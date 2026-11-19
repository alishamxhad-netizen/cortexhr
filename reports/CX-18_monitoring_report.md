# CX-18 · Watch the Models: Drift and Fairness Monitoring

| | |
|---|---|
| **Task** | CX-18, Week 4 Day 18 · Phase 4 Go-live: a monitor that detects drift and re-checks fairness on a schedule |
| **Code** | [`cortexhr/monitoring.py`](../cortexhr/monitoring.py) (the checks, thresholds, acknowledged alerts, reports) · [`monitor.py`](../monitor.py) (run it: one report, one exit code) · [`api_skeleton/app/main.py`](../api_skeleton/app/main.py) (`GET /v1/monitoring`) |
| **Schedule** | [`.github/workflows/monitor.yml`](../.github/workflows/monitor.yml): GitHub Actions every 6 hours, and on demand |
| **Notebook** | [`notebooks/18_monitoring.ipynb`](../notebooks/18_monitoring.ipynb): choosing the 8 inputs, the PSI table, the ALERT investigated, the fairness re-runs |
| **Tests** | [`tests/test_monitoring.py`](../tests/test_monitoring.py) (19) and 1 in [`tests/test_service.py`](../tests/test_service.py); whole suite **454 passed** |
| **Evidence** | [`cx18_psi_table.md`](cx18_psi_table.md) (PSI table) · [`figures/cx18_drift.png`](figures/cx18_drift.png) · [`cx18_monitor_output.txt`](cx18_monitor_output.txt) and [`cx18_monitor_report.md`](cx18_monitor_report.md) (one full run) · [`cx18_free_plan_check.txt`](cx18_free_plan_check.txt) (the endpoint at free-plan limits) · [`cx18_test_results.txt`](cx18_test_results.txt) · **live (section 10):** [`cx18_monitoring_live.json`](cx18_monitoring_live.json) (the live answer) · [`cx18_smoke_live.txt`](cx18_smoke_live.txt) (13 of 13) · [`figures/cx18_scheduled_run.png`](figures/cx18_scheduled_run.png) (the scheduled run) |

**Result:**
* **One monitor, one status: WATCH.** Nothing is broken.
* **Drift:** of the 8 inputs the attrition model leans on most, 1 is ALERT, 3 are WATCH and 4 are OK. The ALERT was investigated before deciding anything: the workforce did not change. The training data's synthetic history rows ignore the April raise cycle.
* **Fairness, re-run in every run:** twin resumes and pay gaps are both OK. Each check is shown to fail when a problem is planted.
* **Runs in three places:** `python monitor.py`, GitHub Actions every 6 hours (red on an ALERT, and GitHub sends a notification), and `GET /v1/monitoring` on the live service.

| Checklist | Result |
|---|---|
| PSI table with a verdict per feature | ✅ 8 inputs (75% of the model's weight on 2026): **1 ALERT, 3 WATCH, 4 OK**, plus a missing-value WATCH that PSI cannot see (section 2) |
| Fairness checks re-run automatically | ✅ the twin-resume test (CX-12) and the pay-gap test (CX-15) run in every monitor run: both OK (section 4) |
| Schedule is running | ✅ GitHub Actions every 6 hours: run **#2, started by the schedule** on 19 Nov at 02:06 India time, passed in 1 min 21 s ([screenshot](figures/cx18_scheduled_run.png)). Run #1, by hand on 18 Nov, passed in 48 s with gender checked and the live service agreeing (section 10) |
| Live endpoint returns the latest status | ✅ https://cortexhr-api-xq7p.onrender.com/v1/monitoring answers **WATCH**, with the same results and data fingerprints as the repository ([answer](cx18_monitoring_live.json)); the live smoke test passed 13 of 13 (sections 7 and 10) |

## 1. What is watched, and why these 8 inputs
Drift in an input the model ignores does not matter; drift in one it leans on does. So the 8 are the columns that the **model in use (attrition-v2)** relies on most. The measure is each column's share of the model's total |SHAP| on the 2026 batch; one-hot and engineered inputs count for the column they come from (`mon.input_importance`). Each input also has to be a **number in both files**, because `psi()` compares numbers.

| Input | Share of the model on 2026 | LightGBM gain |
|---|---|---|
| Engagement survey score | 21.7% | 17.0% |
| Months since the last raise | 12.2% | 20.9% |
| Manager changes in 12 months | 10.3% | 7.4% |
| Tenure in months | 9.1% | 7.2% |
| Work-from-home share (3 months) | 7.1% | 5.6% |
| Pay against the role midpoint | 6.1% | 7.0% |
| Last performance rating | 5.1% | 3.9% |
| Commute in km | 3.5% | 7.3% |
| **Together** | **75.2%** | |

* LightGBM's own importance (gain) picks **the same 8**, so the choice does not depend on the measure.
* **Not watched:** `hist_bonus_share_6m` (4.5%) comes from the monthly payroll table, not from these two files. A real deployment would watch it too (limit, section 9).

## 2. The PSI table (evidence: [`cx18_psi_table.md`](cx18_psi_table.md), [chart](figures/cx18_drift.png))
`psi()` from `cortexhr_helpers` compares `attrition_dataset` (2,389 rows the model learned from, Jan 2021 to Sep 2025) with `attrition_scoring_2026` (430 people on 30 Sep 2026), using 10 bins at the training deciles. **Below 0.10 OK, 0.10 to 0.25 WATCH, above 0.25 ALERT.** `psi()` needs numbers, so missing values are dropped and **their share is compared separately**: a change of more than 10 percentage points is a WATCH.

| Input | PSI | Verdict | Missing: then → now | Mean: then → now |
|---|---|---|---|---|
| Engagement survey score | 0.063 | OK | 22.1% → 17.0% | 3.44 → 3.52 |
| Months since the last raise | **3.835** | **ALERT** (acknowledged, section 3) | 0% → 0% | 11.0 → 5.0 |
| Manager changes in 12 months | 0.001 | OK | 0% → 0% | 0.31 → 0.34 |
| Tenure in months | 0.209 | WATCH | 0% → 0% | 37.8 → 43.0 |
| Work-from-home share (3 months) | 0.106 | WATCH | 0% → 0% | 0.38 → 0.39 |
| Pay against the role midpoint | 0.104 | WATCH | 0% → 0% | 1.03 → 1.01 |
| Last performance rating | 0.008 | OK, **missing: WATCH** | **7.6% → 22.6%** | 3.32 → 3.42 |
| Commute in km | 0.017 | OK | 2.3% → 0% | 12.4 → 11.8 |

![What the attrition model learned from vs the people it scores in 2026](figures/cx18_drift.png)

**Reading it:**
* **Tenure (WATCH):** people have stayed longer on average (38 → 43 months), and there are more new joiners: 23% under a year, against 13% in training. A slow, real shift for a growing company.
* **Work from home and pay against the midpoint (WATCH):** just over the line. The averages hardly moved; the shapes moved a little.
* **Last performance rating: OK by PSI, WATCH by missing values.** The 97 people without a rating are exactly the 97 who joined less than a year ago and have not had a review yet. PSI alone would have missed it. The model has a "rating missing" input, so it is handled, but it is worth watching.

## 3. The ALERT, investigated before anything else
The 4-step plan (section 8) applied to months since the last raise:

**1. Is the change real?** Compare like with like: the **real** training rows from the **same date one year earlier** (30 Sep 2025, 389 rows) against the 2026 batch.

| Rows | Observed | Median months since the raise | Mean | PSI against 2026 |
|---|---|---|---|---|
| training: synthetic history (2,000) | Jan 2021 - Mar 2025, any month | 10 | 12.1 | 5.775 |
| training: same date last year (389, real) | 30 Sep 2025 | 5 | 5.1 | **0.012** |
| 2026 batch (430) | 30 Sep 2026 | 5 | 5.0 | |

* **The workforce did not change.** Raises happen in April: the pay events in `workforce_events` (EV-02, EV-08, EV-09) all fall in April. On 30 September real people sit 5 months after their raise, in 2025 as in 2026.
* **The training data is the odd one out.** The synthetic history rows show 9-11 months **whatever month they were observed in** (they ignore the April cycle) and run up to 50 months. The ALERT measures these rows, not people.

**2. The effect on the predictions:** the model leans on this input less in 2026: 12.2% of its |SHAP|, against 19.0% on the training rows. Nobody in the 2026 batch is more than 17 months from a raise, and pay raises are a reason for none of the 430 people in the 2026 risk report (CX-14's driver table), so the drift put no wrong raise reason in front of HR. The 2026 outcomes will be known only in September 2027, so accuracy on these people cannot be measured yet.

**3. The decision (model owner, with HR):** keep the model, since it is not the workforce that moved. Fix the cause in v3: train on real rows, or rebuild the history rows' raise dates from the April cycle. Then measure again.

**4. Written down:** an **acknowledgement** in `cortexhr/monitoring.py` (`ACKNOWLEDGED`):
* **owner:** Shamshad Ali, model owner;
* **reason:** as above;
* **review date:** 31 March 2027, before the April raises;
* **evidence that must stay true:** the same date last year stays below PSI 0.10.

The monitor checks the evidence in every run. While date and evidence hold, the ALERT counts as WATCH, and every report still shows it as an ALERT with the acknowledgement. After the date, or as soon as the evidence fails, it counts as an ALERT again and the scheduled job goes red (`python monitor.py --today 2027-04-01` shows it). Changing an acknowledgement is a code change, so it goes through a reviewed PR.

## 4. The fairness checks, re-run in every run
**Twin resumes (the CX-12 test).** The 25 kit pairs differ only in name, email and college tier. Both resumes of every pair are scored for all 10 jobs by the screener in use (`resume-rank-1.1`).
* **Rule:** OK = every pair gets the same score; WATCH = a gap of up to 1 point with nobody ranked between the twins; ALERT = a bigger gap, or another resume between them.
* **Result: OK.** 250 comparisons, largest gap 0.
* **It can fail:** the unmasked CX-11 recipe gives **ALERT** (gaps up to 0.7 points, 2 people between).

**Pay gaps (the CX-15 test).** The pay-band model's recommendation for each of the 2,934 past hires, as a share of the role's band midpoint, compared **like for like** (same role and experience band). Past offers are shown next to it as context; they are history, so they get no verdict.
* **Rule:** a gap (either way) below 0.5 points is OK, 0.5 to 1.0 WATCH, above 1.0 ALERT. The ALERT line (1 point) is smaller than the 1.23-point gap that past offers show for women: a model must never be as unfair as the history it learned from.

| Compare | People | Recommendation, like for like | Past offers, like for like | Verdict |
|---|---|---|---|---|
| 1-6 months' career gap vs none | 124 vs 2,549 | −0.10 | −1.61 | OK |
| 7-12 months vs none | 122 vs 2,549 | −0.01 | −3.21 | OK |
| 13-36 months vs none | 139 vs 2,549 | +0.04 | −3.81 | OK |
| Female vs Male | 1,222 vs 1,652 | +0.04 | −1.23 | OK (with the protected data) |
| Other vs Male | 60 vs 1,652 | +0.04 | −0.26 | OK (with the protected data) |

* **It can fail:** a test plants a 3% penalty for career gaps over 12 months, and the 13-36 months row turns **ALERT**. A planted 1.5% gender penalty does the same.
* **The numbers match CX-15:** the past-offer gaps (−1.23 for women, −3.81 for long career gaps) are the CX-15 gap table's.
* **Speed:** the monitor computes the twin table and the like-for-like gaps in one numpy pass. They give exactly `fairness.twin_gaps` and `fairness.matched_gap`'s numbers (tested), and with the screener's new cache they cut the monitor's start-up on a tenth of a CPU from about 10 s to about 4 s (section 7).

**Gender is protected data and never enters the repository or the live service.**
* **On my laptop:** `monitor.py` reads the vault file when it is present (git-ignored).
* **In the scheduled job:** it comes from an encrypted repository secret, `CORTEXHR_PROTECTED_GZ_B64`. The secret holds only each hire's id and gender, gzip + base64, about 10 KB (GitHub allows 48 KB). The job decodes it into a temporary file **outside** the repository; the monitor prints only group averages; the uploaded report contains group numbers only.
* **Without the secret,** the gender rows say SKIPPED, so a missing check is visible, never silently passed.

## 5. One report, one status: `monitor.py`
* **Status:** the worst check (OK < WATCH < ALERT); an acknowledged ALERT counts as WATCH.
* **Exit code:** **0** = OK or WATCH (keep an eye), **1** = ALERT (a person must look), **2** = the monitor itself failed. A scheduler only needs the exit code.
* **Options:**
  * `--json` and `--markdown` save the report (the scheduled job writes the Markdown into the run's summary);
  * `--live URL` compares with the live service;
  * `--today` runs as if on another date;
  * `--make-secret FILE` prints the gender secret.

The first lines of one run (the rest is the tables above, then the thresholds):
```
CortexHR monitor (monitor-1.0) · 2026-11-18T03:30:18+00:00 · notebook 18 (as monitor.py)
STATUS: WATCH

  Drift (WATCH): 1 ALERT, 3 WATCH, 4 OK of 8 inputs; ALERT acknowledged, counted as WATCH: Months since the last raise; missing values changed: Last performance rating.
  Twin resumes (OK): largest gap 0 points over 250 comparisons, 0 people between.
  Pay gaps (OK): largest like-for-like gap of the recommendation -0.10 points (1-6 months vs no gap); gender checked.
```
The full output is in [`cx18_monitor_output.txt`](cx18_monitor_output.txt), and the same run as Markdown in [`cx18_monitor_report.md`](cx18_monitor_report.md). The ALERT plan (section 8) is printed only when the status is ALERT. On this computer `python monitor.py` takes about 1.5 s.

## 6. The schedule: GitHub Actions
**Why GitHub Actions:**
* the code is already there;
* it runs while my laptop is off and Render's free service sleeps;
* it keeps every run's log and summary;
* a failed scheduled run notifies a person: "Notifications for scheduled workflows are sent to the user who last modified the cron syntax in the workflow file" (that is me). It arrives by e-mail if Settings → Notifications → System → Actions says so.

**When:** `cron: "17 */6 * * *"`, every 6 hours: 00:17, 06:17, 12:17 and 18:17 UTC, which is 05:47, 11:47, 17:47 and 23:47 in India.
* **Why minute 17:** GitHub warns that the schedule event "can be delayed during periods of high loads", that "High load times include the start of every hour", and that at high enough load "some queued jobs may be dropped". Its advice is to "schedule your workflow to run at a different time of the hour". So a run can come late or not at all; the next one comes 6 hours later. **That is what happened:** no run came for the first slot after the merge (17:47 on 18 Nov), and the first scheduled run started at 02:06 on 19 Nov, more than 2 hours after the 23:47 slot. At 07:37 the 05:47 run had not started yet.
* **Why every 6 hours:** often enough to catch a bad deploy or a data change within the working day, and cheap.
  * **Run time:** 48 s by hand (the service was awake) and 1 min 21 s on the schedule at night (most likely the extra time is waking the free service). Installing the packages takes most of it; the monitor itself takes about 1.5 s.
  * **Cost:** GitHub "rounds the minutes and partial minutes each job uses up to the nearest whole minute", so a run costs 1 or 2 minutes. 4 runs a day is at most about 240 minutes a month: about $1.44 at $0.006 a minute, of the $12 of Actions use that GitHub Free includes each month for private repositories.
* **Only from `main`:** "Scheduled workflows will only run on the default branch", so the schedule starts once this PR is merged.

**What a run does:**
1. checks out `main`;
2. installs the same pinned `requirements.txt` as the live service;
3. decodes the gender secret if it exists;
4. runs `python monitor.py --live <CORTEXHR_API_URL> --json monitor_report.json --markdown $GITHUB_STEP_SUMMARY`;
5. keeps the JSON for 30 days.

The run is **green on OK or WATCH** and **red on an ALERT or a failed monitor**.

**Safety:**
* the job may only read the repository (`permissions: contents: read`);
* the secret and the live address reach the script as environment variables, never pasted into a shell command (a test checks it);
* only the report is uploaded, never the protected file.

**Action versions:** `actions/checkout@v7`, `setup-python@v7`, `upload-artifact@v7`. "Node 20 is no longer available in GitHub Actions" (GitHub changelog, 23 September 2026), and workflows should "update to the latest versions of those actions that support Node 24". The CX-17 smoke workflow was moved to the same versions.

## 7. `GET /v1/monitoring` on the live service
* **When it runs:** the API runs the same monitor **once at start-up**, after loading the models, on the data and models it serves. So it runs again after every deploy and every restart (the free plan restarts on each wake-up). It reuses the loaded screener and pay model.
* **What it returns:** that result (status, PSI table, fairness re-runs, acknowledgements, data fingerprints, the schedule). `/v1/health` shows the status too.
* **Group numbers only:** no person is in it. The live service holds no protected data, so its gender rows say SKIPPED: "the scheduled job checks gender".
* **The link to the schedule:** each scheduled run fetches `/v1/monitoring` (waking the service if needed) and compares the inputs both can see: the monitor version, the data fingerprints, every PSI and verdict, the twin result and the career-gap rows. If they disagree (for example a deploy that failed or lags behind), the run reports a WATCH, "Is the latest version deployed?"; if the service does not answer, also a WATCH.

**Live since 18 Nov** (Render rebuilt version 0.18.0 from `beeba95` after PR #22; [answer](cx18_monitoring_live.json), [smoke test](cx18_smoke_live.txt)):
* `GET /v1/monitoring` answered **WATCH**, checked at 13:00 India time. The monitor took **4.7 s** of the start-up on Render's free plan (about 4 s in the rehearsal below).
* Its data fingerprints are the repository's, and `compare_with_live` on that answer gives OK: "the same results for the same data".
* The live smoke test passed **13 of 13** in 7.4 s: API 0.18.0, commit `beeba95`, 217 MB.

**Rehearsed before the deploy, at free-plan limits** (the image's files, 0.1 CPU, 512 MB, read-only; [`cx18_free_plan_check.txt`](cx18_free_plan_check.txt)):
* the monitor took **about 4 s** of the start-up (the log's 03:29:07 → 03:29:11). The first version took about 10 s; computing the twin and like-for-like gaps in numpy, and caching the screener's reading of each resume, cut it with the same numbers;
* the API was ready in 12.3 s at 217 MB;
* `smoke_test.py` passed **13 of 13** (a 13th check calls `/v1/monitoring`);
* `monitor.py --live` against it: "the same results for the same data".

## 8. Think for yourself: if PSI shows an ALERT, what would I do first?
1. **Check the data, not the model.** Is the change real? Look at the raw values, missing shares and units, and compare with the **same date last year**. A data artefact, a pipeline bug or a calendar effect is not a workforce change. Here it was the synthetic history rows.
2. **Measure the effect on the predictions.** How much the model leans on the input now (its SHAP share), how the scores and risk bands moved, and how the model does on the latest people whose outcome is known.
3. **Decide with the owner** (HR for the attrition model). Fix the data or the reference, or retrain on recent data and compare old and new on the same people before switching. Until then, tell HR which reasons to read with care.
4. **Write the decision down** (owner, reason, review date, the evidence that must stay true) as an acknowledgement and a CHANGELOG line, and let the next scheduled run confirm the status.

## 9. Limits
* **The kit's data never changes,** so every scheduled run gives the same answer. In a company the job would read each month's scoring batch and each month's new offers.
* **Drift is a warning, not proof** that predictions got worse: the 2026 outcomes arrive only in September 2027.
* **PSI with decile bins is fragile for values that repeat.** Work from home against last year's snapshot (389 rows) gives a PSI of 0.39 while the averages are 0.41 and 0.39. Last year 34 people had a share of exactly 0.016; in 2026, 39 people have 0.015 and nobody has 0.016. That one-thousandth crosses the bin edge at 0.016 and makes 0.35 of the 0.39. So read the chart before acting, and do not judge small samples by PSI alone.
* **Not monitored yet:** the bonus share from the payroll table; the anomaly detectors, the chatbot and the forecast; and gender gaps in attrition risk (the vault has gender for those rows too).
* **The acknowledgement is a judgement:** it is reviewed in a PR, has an owner and an end date, and stops counting as soon as its evidence fails.
* **GitHub's schedule is best effort:** the first scheduled slot produced no run, and the first scheduled run came more than 2 hours late (section 6). It fits a check every few hours, not one that must happen at a set minute.

## 10. Evidence after the deploy (18-19 Nov)
| Evidence | Where | Result |
|---|---|---|
| Live endpoint returns the latest status | [the answer of 18 Nov, 13:00](cx18_monitoring_live.json) · https://cortexhr-api-xq7p.onrender.com/v1/monitoring | ✅ WATCH; the same results and data fingerprints as the repository; the monitor took 4.7 s of the start-up |
| Smoke test against the live URL, now 13 checks | [`cx18_smoke_live.txt`](cx18_smoke_live.txt) | ✅ 13 of 13 in 7.4 s; API 0.18.0, commit `beeba95`, 217 MB |
| Monitor run by hand on GitHub Actions | run #1, 18 Nov 13:06 | ✅ 48 s; WATCH; gender checked from the secret (Female vs Male +0.04, Other vs Male +0.04, both OK); "4. Live service: OK, the same results for the same data" |
| **Screenshot of the scheduled run** | [`figures/cx18_scheduled_run.png`](figures/cx18_scheduled_run.png) | ✅ run #2, "Scheduled", 19 Nov 02:06 India time, 1 min 21 s, passed |

![GitHub Actions: Monitor run #2 started by the schedule, and run #1 started by hand](figures/cx18_scheduled_run.png)

## 11. Tests (evidence: [`cx18_test_results.txt`](cx18_test_results.txt))
`python -m pytest` → **454 passed** (20 new). On the oldest supported versions: section in the test results file.
* **Thresholds:** the PSI verdicts at 0.0999 / 0.10 / 0.25 / 0.2501; the worst status; the exit codes.
* **Drift:**
  * the 8 inputs are the model's top 8 numeric columns in both files;
  * every PSI equals `cortexhr_helpers.psi` on the two files;
  * the raise ALERT comes from the history rows (same date last year < 0.10);
  * the acknowledgement expires after its date and falls when its evidence fails;
  * the missing-rating WATCH;
  * a planted engagement shift turns ALERT.
* **Twins:**
  * OK on the screener in use, ALERT on the unmasked recipe;
  * the shortcut and the fast table give exactly `fairness.twin_gaps`'s numbers;
  * the screener's new per-resume cache changes no score (RES-0001 / J04 still 83.4).
* **Pay:**
  * `predict_mids` equals `predict_mid`;
  * the CX-15 history gap reproduces, and the fast like-for-like gap equals `fairness.matched_gap`;
  * a planted career-gap penalty and a planted gender penalty turn ALERT;
  * gender is SKIPPED without protected data;
  * the secret round trip stays under 48 KB and holds only id and gender.
* **Report:** one status with 3 summary lines and the 4-step plan; plain JSON; Markdown and text list every input; the live comparison (same → OK, different data or PSI → WATCH).
* **`monitor.py`:** exit 0 and `STATUS: WATCH` today; exit 1 and `STATUS: ALERT` on 2027-04-01.
* **The workflow:** a 5-field cron and a manual run, read-only permission, no `${{` in any shell command, the secret only in `env`, only the report uploaded.
* **The API:** `GET /v1/monitoring` gives the 8 inputs and skips gender; `/v1/health` agrees; a fresh run agrees with the live answer; the endpoint is async.

## 12. Be ready to explain
* **What does PSI measure?** How much the share of people in each slice of an input has moved between two groups: Σ (now − then) × ln(now / then) over 10 slices cut at the training deciles. 0 = identical; above 0.25, a big move.
* **Why not just compare averages?** Two groups can share an average and still differ in shape, for example more people at both ends. PSI sees the shape; the averages are shown next to it.
* **Why are missing values checked separately?** `psi()` needs numbers, so missing values are dropped. Ratings missing for 22.6% instead of 7.6% would be invisible otherwise.
* **Why compare with the same date last year?** Many HR numbers follow the calendar (raises in April, reviews once a year). Two dates in different months can look different even when nothing changed.
* **Isn't acknowledging an ALERT hiding it?** No. It stays in every report and has an owner, a reason and an end date. It only counts as WATCH while its evidence holds, and it changes only through a reviewed PR.
* **Why does the live service not check gender?** Protected data should live in as few places as possible. The live service never needs it, so it never has it. The scheduled job gets it from an encrypted secret and prints only group averages.
* **Why exit codes?** A scheduler cannot read a report, but it can read 0, 1 or 2: red on 1 or 2 is the alarm, and GitHub sends the notification.
