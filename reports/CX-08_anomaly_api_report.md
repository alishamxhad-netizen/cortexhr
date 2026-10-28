# CX-08 · Your First API: the Anomaly Service

| | |
|---|---|
| **Task** | CX-08, Week 2 Day 8 · Module M2 Attendance & Payroll Intelligence |
| **Code** | [`cortexhr/scoring.py`](../cortexhr/scoring.py) (build, save, load, score) · [`api_skeleton/app/main.py`](../api_skeleton/app/main.py) (endpoints) · [`api_skeleton/app/schemas.py`](../api_skeleton/app/schemas.py) (validation) |
| **Models** | [`models/`](../models): `anomaly_attendance_v1.joblib`, `anomaly_payroll_v1.joblib`, `reason_codes_v1.json`, `models_info.json` |
| **Tests** | [`tests/test_api.py`](../tests/test_api.py): 14 test functions / 23 cases; whole suite **147 passed** |
| **Evidence** | [`cx08_curl_session.txt`](cx08_curl_session.txt) (curl commands and responses) · [`cx08_test_results.txt`](cx08_test_results.txt) |

**Result:** a running FastAPI service with:
* `POST /v1/anomaly/attendance` and `POST /v1/anomaly/payroll`, each returning one row in **exactly the `sample_anomaly_results` columns**;
* batch versions of both, which score up to 1,000 rows and rank the flags by money at risk;
* `GET /v1/health`.

The models are read from `models/` **once**, when the app starts. **Re-scoring all 451 CX-07 flags through the API gives the same reason code, sentence and rupee amount for every one.**

## 1. What was saved in `models/`

A model file alone is not enough to score one new row the way the batch audit does. The audit compares each row with **the person's usual month** and with **the whole population**. So each *bundle* (one joblib file per detector) holds:

| Part | Why the API needs it |
|---|---|
| `forest` (IsolationForest, 300 trees, fitted without labels) | the model itself |
| `features`, `thresholds`, `contamination`, `seed` | exactly which inputs and rules it was built with |
| `train_scores` (sorted) | turns one row's raw score into the same 0-1 number it gets in the batch |
| `reference` / `usual` | each employee's usual fixed pay, PF, tax rate, hours, lateness …, plus a company-wide row for new joiners |
| `signal_stats` | what "normal" looks like for every feature, so a model-only flag still gets a plain reason |
| `known_payslips` (payroll) | payslips already on file, so a **second payment for a month already paid** is caught even when it arrives alone |
| `model_version`, `trained_at`, `trained_on` (rows, months, md5 of the CSV), `library_versions` | **traceability**: every result says which model made it, and the model says which data and code made it |

The reason-code logic is saved as readable data in `reason_codes_v1.json`. It lists every code, whether it is *proven* or *please check*, its base sentence, how money at risk is estimated and the ranking order. `models_info.json` summarises the versions without opening a binary file.

Build them with `python -m cortexhr.scoring` (about 3 seconds). Each bundle is about 0.6 MB.

**A lesson from saving:** my first bundle, pickled with pandas 3.0, could not be opened by pandas 2.2, because pandas 3 stores text columns in a new format. The tables are now stored as plain lists and rebuilt as tables when loading, so pandas 2.2 / scikit-learn 1.7 can load them.
* The health check reports `same_library_versions`.
* scikit-learn prints a warning when versions differ, because a model pickled by one version is not guaranteed to work in another.

## 2. The endpoints

| Method and path | Input | Output |
|---|---|---|
| `GET /v1/health` | | status, both model versions, when they were trained and loaded, `models_loaded_times`, limits |
| `POST /v1/anomaly/attendance` | one employee-month (`AttendanceIn`) | one row, official format |
| `POST /v1/anomaly/payroll` | one payslip (`PayrollIn`) | one row, official format |
| `POST /v1/anomaly/attendance/batch` | `{"rows": [...]}` up to 1,000 | summary + flags ranked by money at risk |
| `POST /v1/anomaly/payroll/batch` | `{"rows": [...]}` up to 1,000 | summary + flags ranked by money at risk |

**Changes to the skeleton, and why:**
* **`AttendanceIn` is extended.** The skeleton had no `month`, record id, paid leave, unpaid days or longest unpaid streak, and the detector needs all of them (e.g. "is this absence covered by approved leave?").
* **`PayrollIn` is new.** The skeleton had no payroll input.
* **`AnomalyOut` now has all 12 sample columns,** not the skeleton's 6. The task asks for the sample output format.
  * `flagged` is `"Y"` / `"N"` as in the sample (the skeleton had `true` / `false`).
  * A normal row returns `"N"`, no reason code, `"Nothing unusual was found."` and no money.

**Models load once.**
* `load_bundles()` runs inside FastAPI's `lifespan`, at start-up, and stores the bundles on `app.state`.
* Every request only reads `app.state`.
* `scoring.LOAD_COUNT` counts disk reads. After 9 requests the running server still reports `models_loaded_times: 1`, and the test `test_models_load_once_not_per_request` checks this.

## 3. Validation: a clear 422 for bad input, but never for a real mistake

Pydantic checks types, required fields, ranges (`present_days` 0-31, `avg_hours_worked` 0-24, fixed pay > 0), the id formats (`EMP-0001`) and that `month` is the first day of a month.

It also checks that days add up: present + paid leave + unpaid ≤ scheduled, late arrivals ≤ days present, and payable + LOP days ≤ 31. **Misspelt fields are rejected** (`extra="forbid"`), so `"present_day": 20` is not silently ignored.

**Real mistakes must pass validation so the detector can catch them.** A negative net pay, a 10x gross, 102 overtime hours and an 18.9-hour day are all valid input. **All 14,694 real rows of both sheets pass validation** (checked), and a test sends three real mistakes and expects them to be *flagged*, not rejected.

The default 422 is rewritten into one message a person can act on:
```json
{
  "error": "invalid_input",
  "message": "The request has 3 problems. Fix them and send it again.",
  "problems": [
    {"field": "month", "problem": "month must be the first day of the month, e.g. 2026-09-01", "you_sent": "2026-09-15"},
    {"field": "scheduled_days", "problem": "Field required", "you_sent": "(missing)"},
    {"field": "present_days", "problem": "Input should be less than or equal to 31", "you_sent": 45}
  ]
}
```
It never echoes a whole row or a 1,000-row list back (`"you_sent": "(a list of 1001 items)"`).

## 4. curl commands and responses (evidence)

Start the service from the repo folder and leave that terminal open:
```
python -m uvicorn api_skeleton.app.main:app --port 8000
```
Then, in a second terminal (on Windows PowerShell write `curl.exe`; add `| python -m json.tool` to pretty-print):

**A 10x decimal slip:**
```
curl -s -X POST http://127.0.0.1:8000/v1/anomaly/payroll -H "Content-Type: application/json" --data "@api_skeleton/examples/payroll_decimal_slip.json"
```
```json
{"result_id": "AN-0001", "source_dataset": "payroll_monthly_features", "record_id": "PI-001855", "employee_id": "EMP-0526",
 "period": "2025-08-01", "anomaly_score": 1.0, "flagged": "Y", "reason_code": "GROSS_ABOVE_NORM",
 "reason_text": "Gross pay of Rs 5,65,882 is 10 times what fixed pay, overtime and bonus add up to (Rs 56,588).",
 "money_at_risk": 509293.44, "model_version": "iforest-payroll-1.0", "scored_at": "2026-10-28 03:24:54"}
```

**The same person and month again, under a new payslip id:**
```
curl -s -X POST http://127.0.0.1:8000/v1/anomaly/payroll -H "Content-Type: application/json" --data "@api_skeleton/examples/payroll_second_payment.json"
```
```json
{"record_id": "PI-NEW-0001", "flagged": "Y", "reason_code": "DUPLICATE_PAYMENT",
 "reason_text": "This is a second payslip for EMP-0004 for April 2025, so net pay of Rs 1,28,547 would be paid twice.",
 "money_at_risk": 128546.7, "...": "..."}
```

**An impossible month of attendance:**
```
curl -s -X POST http://127.0.0.1:8000/v1/anomaly/attendance -H "Content-Type: application/json" --data "@api_skeleton/examples/attendance_impossible_hours.json"
```
```json
{"record_id": "AF-03346", "anomaly_score": 1.0, "flagged": "Y", "reason_code": "IMPOSSIBLE_HOURS",
 "reason_text": "An average of 18.9 hours a day for every day present in January 2026 is not humanly possible.",
 "money_at_risk": null, "model_version": "iforest-attendance-1.0", "...": "..."}
```

**A normal payslip** (`payroll_normal.json`) returns `"flagged": "N"`, `"reason_code": null` and `"reason_text": "Nothing unusual was found."`.

**Bad input** (`attendance_bad_input.json`) returns **HTTP 422** with the message in section 3.

**A whole payroll run, February 2026** (418 payslips, about 0.15 s):
```
curl -s -X POST http://127.0.0.1:8000/v1/anomaly/payroll/batch -H "Content-Type: application/json" --data "@api_skeleton/examples/payroll_run_2026_02.json"
```
```json
{"model_version": "iforest-payroll-1.0", "rows_scored": 418, "rows_flagged": 14, "money_at_risk_total": 975239.26,
 "results": [
   {"result_id": "AN-0001", "record_id": "PI-004312", "reason_code": "GROSS_ABOVE_NORM", "money_at_risk": 562909.5, "...": "..."},
   {"result_id": "AN-0002", "record_id": "PI-004191", "reason_code": "FIXED_PAY_JUMP", "money_at_risk": 151101.3, "...": "..."},
   {"result_id": "AN-0003", "record_id": "PI-D00001", "reason_code": "DUPLICATE_PAYMENT", "money_at_risk": 86641.0, "...": "..."},
   "... 11 more"]}
```

The full session, with every response and the server log, is in [`cx08_curl_session.txt`](cx08_curl_session.txt). The interactive docs at http://127.0.0.1:8000/docs let you try every endpoint from the browser.

## 5. Tests (evidence)

All of these pass (`tests/test_api.py`, FastAPI's `TestClient`, no server or vault needed):

| Test | Checks |
|---|---|
| `test_health_shows_both_versioned_models` | both models loaded, versions and training data shown |
| `test_models_load_once_not_per_request` | 10 requests later, the load count is unchanged and equal to `models_loaded_times` |
| `test_payroll_endpoint_returns_the_official_format` | the 12 sample columns in order; decimal slip → `GROSS_ABOVE_NORM`, Rs 5,09,293 |
| `test_attendance_endpoint_returns_the_official_format` | the 12 columns; 18.9-hour days → `IMPOSSIBLE_HOURS`, no money |
| `test_a_normal_row_is_not_flagged` | `"N"`, no code, no money (both endpoints) |
| `test_a_second_payment_for_a_month_already_paid_is_caught` | an old payslip under a new id → `DUPLICATE_PAYMENT`, money = net pay |
| `test_bad_attendance_input_returns_a_clear_422` (7 cases) | missing field, text instead of a number, 45 days, mid-month date, bad employee id, misspelt field, days not adding up: each a 422 naming the field |
| `test_bad_payroll_input_returns_422` (4 cases) | negative fixed pay, text gross, 40 payable days, unknown bonus type |
| `test_validation_lets_real_mistakes_through_to_the_detector` | negative net, 10x gross, 102 overtime hours: 200 and flagged |
| `test_batch_scores_a_whole_run_ranked_by_money` | the Feb 2026 run: 418 scored, ranked by money, duplicates caught, total adds up |
| `test_batch_limits` | 1,001 rows → 422 (short), repeated id → 422, empty → 422, 2 MB+ → 413 |
| `test_api_matches_the_batch_audit` | all 451 CX-07 flags re-scored through the API: same code, sentence and money |
| `test_saved_models_are_up_to_date` | `models/` matches the current data (md5) and code; skipped across scikit-learn versions, with the reason shown |
| `test_scores_do_not_depend_on_the_last_digits` | the same model used on another computer (scores off in the 15th decimal) gives identical flags, reasons, money **and** 0-1 scores |

Whole suite: **147 passed** (pandas 3.0 / scikit-learn 1.9, Linux and Windows). On pandas 2.2 / scikit-learn 1.7 / FastAPI 0.115: 146 passed, 1 skipped (the model comparison, by design).

## 6. Think for yourself: a batch endpoint. What limits would you set?

Built and tested, as `POST /v1/anomaly/{attendance|payroll}/batch`:

| Limit | Value | Why |
|---|---|---|
| Rows per call | **1 to 1,000** (422 outside) | One monthly payroll run is about 430 payslips, so one call covers a whole run with room to grow. 1,000 rows score in about 0.2 s, far below any timeout. Bigger jobs should be split or run offline. |
| Request size | **2 MB** (413 before parsing) | A full 1,000-row batch is about 0.6 MB. Anything larger is a mistake or an attack, and it is refused before the server reads it. |
| Unique record ids | **each id once per batch** (422) | The same payslip twice is a client error. Two *different* payslips for the same person and month are a duplicate payment, which is caught and flagged. |
| Response size | **flags only by default** (`?include_unflagged=true` for all rows) | A 418-row run returns 14 flags, not 404 "nothing unusual" rows. |
| Error echo | **never the whole input** | A 422 for 1,001 rows is 231 bytes, not 0.5 MB. |

**Not built yet (CX-17, go-live):**
* authentication: only payroll and HR may call it;
* a per-client rate limit, for example 60 calls a minute;
* request logging with the `model_version` of every answer;
* a timeout.

## 7. Honest limits

* **"Usual" values come from the training months** (Apr 2025 - Sep 2026). That is right for scoring a *new* month: it is compared with the person's history. Re-scoring an old month compares it with a history that includes itself, which is what the batch audit did too.
* **The service has no memory of new payslips.** A second payment is caught if the first is in the saved history or in the same batch call. Two calls for a *new* month would not see each other. A real system would check the payroll database.
* **New joiners** have no history, so they are compared with company-wide medians. Their first month can look unusual.
* **Scores differ in the last digits between computers.** `models/` was built on Linux and is used on Windows. Many ordinary payslips share exactly the same score, so a 1e-16 difference could move a payslip's 0-1 score by up to 0.01 (never its flag, reason or money). `score_percentile()` now compares with a 1e-9 tolerance. This was found by `test_saved_models_are_up_to_date` failing on Windows.
* **Pickled models are tied to library versions.** `models/` was built with scikit-learn 1.9.1 and pandas 3.0.6, which are on my laptop too. Rebuild with `python -m cortexhr.scoring` after upgrading. CX-17 will freeze exact versions in `requirements-lock.txt`.

## 8. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| Why load the model at start-up? | Reading a 0.6 MB file and rebuilding the forest takes about 0.1 s. Doing it per request wastes that every time and can fail mid-day. Loading once means every request only does the scoring. |
| What does Pydantic do here? | It checks every request against the schema (types, ranges, required fields, my own rules such as "days must add up") and FastAPI turns any failure into a 422 before my code runs. |
| Why doesn't validation reject a negative net pay? | Because that is a real payroll mistake we want to *flag*. Validation only rejects input that cannot be a real record. |
| How do you know the API gives the right answers? | A test re-scores all 451 CX-07 flags through the API and gets the identical reason, sentence and money. |
| What is model versioning for? | Every result carries `model_version` (`iforest-payroll-1.0`), and the bundle records the data's md5 and the library versions. Any answer can be traced to the exact model and data that produced it. |
