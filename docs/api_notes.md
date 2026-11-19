# API notes

How each endpoint was designed before it was built: its inputs, its outputs and what it must never accept. Since CX-17 all of them are built; the full list of 14 endpoints (13 in CX-17, then `/v1/monitoring` in CX-18) is in the [README](../README.md#endpoints-v1), and each section below ends with **what changed when it was built**.

## Resume ranking (idea from CX-11; built in CX-17)

`POST /v1/resumes/rank` ranks the resumes for one job. It is a shortlist aid for a recruiter: every candidate decision is made by a person.

### Input
```json
{
  "job": {"job_id": "J04"},
  "resumes": [
    {"resume_id": "RES-0001", "text": "...the resume as plain text..."},
    {"resume_id": "RES-0002", "text": "..."}
  ],
  "top_k": 10
}
```
| Field | Rule |
|---|---|
| `job` | either `{"job_id": "J01"}` from `job_descriptions`, or a full job: `title`, `required_skills` (1-10), `nice_to_have_skills` (0-10), `min_experience_years`, `description_text` |
| `resumes` | 1 to 500 resumes; `resume_id` unique; `text` 50 to 20,000 characters (a PDF/DOCX is converted to text before the call) |
| `top_k` | 1 to 100, default 10 |
| **never accepted** | `name`, `gender`, `age`, `date_of_birth`, `marital_status`, `religion`, `caste`, `photo`, `college`, `college_tier`, `city`, `current_company`: the request schema forbids extra fields (422), and the text is masked on the server before scoring (`resumes.mask_personal`, which also removes *Gender: …* / *Date of birth: …* lines inside the text) |

### Output
(the first result is the real score of RES-0001 for J04 from `ResumeRanker`, version 1.1 after the CX-12 fairness fixes)
```json
{
  "job_id": "J04",
  "model_version": "resume-rank-1.1",
  "ranked": [
    {"rank": 1, "resume_id": "RES-0001", "score": 83.4,
     "points": {"required": 50.0, "nice": 12.0, "text": 21.4},
     "required_found": ["Python", "Machine Learning", "scikit-learn", "SQL", "Model Deployment"],
     "required_missing": [],
     "nice_found": ["TensorFlow", "PyTorch", "MLOps"],
     "years_found": 4.8, "meets_min_years": true,
     "explanation": "83/100: 5 of 5 must-have skills = 50 points; 3 nice-to-have = 12; wording match = 21. Not scored: 4.8 years, meets the 3-year minimum."}
  ],
  "scored": 2,
  "features_used": ["required skills found", "nice-to-have skills found", "TF-IDF wording match of the masked resume, counting job-ad words only"],
  "features_never_used": ["name", "email", "city", "employer", "college tier", "gender", "age", "date of birth", "marital status", "religion"],
  "note": "A shortlist aid. Small score differences are not meaningful (CX-11: a 0.1-point gap split a Strong and a Partial match); a person reviews every candidate."
}
```

### Errors and limits
| Case | Answer |
|---|---|
| Bad input (unknown job, empty text, extra field such as `gender`) | 422 naming each problem, as the other endpoints do |
| More than 500 resumes or more than 2 MB | 422 / 413 |
| A resume with no skills section | still scored, plus `"warning": "few skills found; check the resume by hand"` (CX-11 misranks show these are under-ranked) |

### Why these choices
- **Text in, not a parsed profile:** the server masks the text itself, so a caller cannot slip a protected field into the score.
- **Points, not just a rank:** a recruiter can check the arithmetic and the missing skills.
- **Years shown but not scored:** more years mostly rewards age and penalises career breaks (CX-11 report).
- **Only job words count (CX-12):** the wording match uses only words that appear in the job ads (without their *Location* line), so a hobby, a career-break line or a personal detail cannot move a score. A new job ad is checked for gender-coded words before it is used, because its words become the yardstick.
- **Every response carries `model_version`,** like the anomaly service, so a ranking can be traced to the exact model.
- The chatbot already understands *"score this resume for Data Analyst"* (`resume_score_request`); once built, `hr_services.AIServices` can call this endpoint.

### Fairness checks before release (CX-12)
| Check | Where | Pass |
|---|---|---|
| The kit's 25 twin pairs, all 10 jobs | `tests/test_fairness.py` | every twin gap 0.0 |
| 7 one-detail edits on all 185 resumes (city, tier, employer, a relocation city, a *Gender* line, *women's*, a career break) | `tests/test_fairness.py` | no score moves |
| Ranking quality vs the human labels | `tests/test_fairness.py` | at least 47 / 48 top-5 hits, NDCG@5 at least 0.95 |
| Group gaps and shortlist rates by gender and college tier | `notebooks/12_fairness_audit.ipynb` (needs the vault) | reviewed by a person; see `reports/cx12_fairness_statement.md` |

### Built in CX-17: what changed
`POST /v1/resumes/rank`, HR and Admin only (`X-Demo-User`), as designed. Changes:
- **Input names:** `{"job_id": "J03", "resumes": [{"resume_id": "...", "resume_text": "..."}]}`; `resume_text` 30 to 20,000 characters; `resume_id` optional (R1, R2 … in order) and unique.
- **Only the 10 job ads** (`GET /v1/resumes/jobs` lists them), not a custom job: a new ad must first be checked for gender-coded words, because its words become the yardstick (CX-12).
- **50 resumes per call, not 500:** 50 take 0.13 s on a laptop and about 2 s at the free plan's 0.1 CPU; 500 would hold one of its 2 worker threads for about 20 s. Larger lists are sent in several calls.
- **No `top_k`:** every resume comes back, ranked. `points` is three fields (`points_required`, `points_nice`, `points_text`), and the masking and "years never scored" are stated in `note`.
- **Not built yet:** the *"few skills found"* warning.

## Pay-band recommendation (idea from CX-15; built in CX-17)

`POST /v1/pay/band` recommends an offer range for one hire. It is advice for the hiring manager and HR: a person makes the offer.

### Input
```json
{"role_id": "R002", "prior_experience_years": 4, "job_level": 1, "market_index": 1.0}
```
| Field | Rule |
|---|---|
| `role_id` | a role with a 2026 band (47 roles in `salary_training`) |
| `prior_experience_years` | 0 to 45 |
| `job_level` | optional, 1 to 5; default = the role's level |
| `market_index` | optional, default 1.0 (April 2026 prices); 1.055 a year later |
| **never accepted** | `gender`, `age`, `date_of_birth`, `career_gap_months`, `marital_status`, `current_salary`, `location`, `education`, `name`: the request schema forbids extra fields (422) |

### Output
(the real answer of `pay-band-1.0` for this input)
```json
{
  "role_id": "R002", "job_level": 1, "prior_experience_years": 4.0,
  "low": 460000, "mid": 510000, "high": 565000,
  "role_band_2026": {"min": 400000, "mid": 500000, "max": 650000},
  "based_on_past_hires_in_role": 279,
  "model_version": "pay-band-1.0",
  "note": "Advice for the hiring manager and HR, who make the final decision. Based on past offers in 2026 rupees, job-related inputs only; career gaps, gender and background are not used."
}
```

### Errors and limits
| Case | Answer |
|---|---|
| Unknown role, or a role without a 2026 band | 404: *"HR sets the band first"*; never a guess |
| Experience outside 0-45, a level outside 1-5, an extra field such as `gender` | 422 naming each problem |
| Who may call it | HR, ADMIN and hiring managers (`X-Demo-User`); an employee gets 403, because offers are confidential |

### Why these choices
- **A range, not a number:** inside a role the model explains about 3% of the differences between people, so one number would pretend to know more than it does.
- **Current salary is never asked for:** basing an offer on past pay carries past pay gaps forward.
- **Loaded from `models/pay_band_v1.json`:** plain numbers, so any library version gives the same answer (tested).

### Fairness checks before release (CX-15)
| Check | Where | Pass |
|---|---|---|
| Gender, career gap, location, education and skills count never change a prediction | `tests/test_pay.py` | identical predictions |
| The career-gap penalty is neutralised, not copied | `tests/test_pay.py` | 24 months' gap = 0 months' gap |
| Gaps by gender and career gap, history vs model | `notebooks/15_pay_bands.ipynb` (needs the vault) | shipped model within ±0.1 points; reviewed by a person |
| New offers made with the band | CX-18 monitoring | the same gap table on every new batch of hires |

### Built in CX-17: what changed
`POST /v1/pay/band` and `GET /v1/pay/roles`, with the input, output and errors above: a protected field gets its own 422 (*"gender is never used: …"*), an unknown role a 404 that points to `GET /v1/pay/roles`. One change:
- **Open to anyone, not only HR, Admin and hiring managers.** The answer depends only on job inputs and is the same whoever asks, so it reveals nothing about a person; and the try-it page needed one model a visitor can use without signing in. A company that keeps its bands confidential would put the page behind sign-in and bring back the 403 for employees; one that publishes pay ranges in job ads (as pay-transparency rules increasingly require) can leave it open.

## Headcount forecast (idea from CX-16; built in CX-17)

`GET /v1/forecast?department_id=ALL&metric=headcount_end` returns the saved 6-month forecast. It is read from `models/forecast_v1.json` (`headcount-flow-1.0`), so a request never re-fits a model.

| Query | Rule |
|---|---|
| `department_id` | `ALL` (default) or `D01`-`D10`; anything else → 404 with the valid list |
| `metric` | `headcount_end` (default), `exits`, `attrition_rate_monthly_pct` or `hires`; exits, attrition and hires exist for `ALL` only → 404 otherwise |

### Output
(the real first row of `headcount-flow-1.0`)
```json
{"model_version": "headcount-flow-1.0", "trained_through": "2026-09",
 "note": "A forecast with an 80% range, not a promise: assumes no hiring freeze, hiring drive or pay change in the forecast months. For planning, reviewed by a person.",
 "rows": [{"forecast_id": "FC-0001", "metric": "headcount_end", "department_id": "ALL", "forecast_month": "2026-10-01",
           "forecast_value": 442.8, "lower_80": 438.0, "upper_80": 448.0, "...": "5 more months"}]}
```

### Why these choices
- **Every row carries its range and the note,** so nobody reads 449 as a promise.
- **Who may call it:** headcount totals are not personal data, so every logged-in role can see the company and department forecast. There is no per-person information in it.
- **Scenarios** (`future_events`, e.g. a planned hiring drive) re-fit in about 2 seconds, too slow for a busy endpoint. A later `POST /v1/forecast/scenario` would run them for HR only, with a rate limit.
- **Freshness:** the response says `trained_through`. The forecast is re-run monthly as actuals arrive (CX-18 can warn when it is more than 2 months old).

### Built in CX-17: what changed
`GET /v1/forecast` as designed: the same query rules, a 404 that lists the departments that have the metric, and `trained_through` and the note in every answer. One change: **open to anyone**, not only signed-in roles, because it holds totals and no person.

## Attrition risk list (new in CX-17)
`GET /v1/attrition/risk?band=High&department_id=D04&limit=20` lists people from the 2026 risk report, highest score first, so HR can see who to talk to first without asking for people one by one.
- **Who:** HR and Admin only (an employee gets 403, no sign-in 401), like `GET /v1/attrition/risk/{employee_id}` (CX-14): an individual risk score is sensitive.
- **Query:** `band` High / Medium / Low, `department_id` D01-D10, `limit` 1-100 (default 20); anything else → 422.
- **Output:** `model_version`, `as_of`, `matching` (people who match), `returned`, and `rows` in the `sample_attrition_risk` format, each with its 3 drivers and the human-review note.

## Monitoring status (new in CX-18)
`GET /v1/monitoring` returns the latest drift and fairness status, so anyone (a person, the scheduled job, a dashboard) can see whether the models still work on the people they score.
- **Who:** anyone. It holds group numbers only: PSI per input, twin-resume gaps, like-for-like pay gaps. No person's data, no score of anyone.
- **When it is computed:** once at start-up, after the models load, by the same `cortexhr.monitoring.run()` as `monitor.py`, on the data and models the service serves. A new deploy or a restart (the free plan restarts on each wake-up) runs it again. The endpoint is `async` and only returns the stored result, so it answers at once.
- **Output** (`MonitoringOut` in `schemas.py`):
  - `status` (OK / WATCH / ALERT: the worst check), `monitor_version`, `checked_at`, `where`, `seconds`, `summary` (3 lines);
  - `drift`: the PSI table, one row per input with its verdict, missing shares, means and any acknowledgement (owner, reason, review date, the evidence and whether it still holds);
  - `fairness`: `twins` (250 comparisons, largest gap, people between) and `pay` (the like-for-like rows, each with its verdict);
  - `thresholds`, `data` (a fingerprint of each data file), `models`, `if_alert` (the 4-step plan) and `schedule`.
- **Health:** `/v1/health` carries `monitoring` with `monitor_version`, `status` and `checked_at`.
- **Protected data:** the live service has none, so the gender rows say SKIPPED ("the live service holds no protected data; the scheduled job checks gender"). That is a choice, not a gap: the scheduled job checks gender from an encrypted secret.
- **Who checks the endpoint:** every scheduled run of `monitor.py --live` fetches it and compares what both can see (monitor version, data fingerprints, every PSI and verdict, the twin result, the career-gap rows). A difference is a WATCH ("Is the latest version deployed?"); so is no answer.

### Why these choices
- **Computed at start-up, not on each call:** the monitor takes about 4 s on a tenth of a CPU, too long for a request, and its inputs only change with a deploy.
- **No protected data in the live service:** it never needs gender to serve its models, so it never has it.
- **Not built (yet):** a forecast freshness warning (the CX-16 idea above); the monitor watches the attrition inputs, the twin test and the pay gaps only.

## Calling the API from the Insights Console (CX-19)
The console (`console/`) is a client of this API like any other; it adds no endpoint.
- **Where it calls from:** the console's server, never the person's browser. So the browser setting `CORTEXHR_CORS_ORIGINS` does not affect it, and the API's address is one setting: `CORTEXHR_API_URL`.
- **Who it says the person is:** the console sends `X-Demo-User` from its **You are** choice (HR manager EMP-0011, Employee EMP-0188, Admin EMP-0099). The API decides what that person may see, exactly as for any caller.
- **Request ids:** the console sends its own `X-Request-ID` (`con-` + 12 hex), which the API keeps. One request has one id in both logs, and the console quotes it when the API fails.
- **Time limits:** 15 s to connect and 120 s to answer, because the free plan's API takes about a minute to wake up.
- **Errors:** the API's error bodies (`{"detail": {"error", "message"}}` for 401/403/404, `{"error", "message", "problems"}` for 422, `{"error", "request_id", "message"}` for 500) are turned into one plain message each; the 422 problems are listed field by field.
- **What it calls:** at page load `GET /v1/health`, `GET /v1/monitoring` and `GET /v1/pay/roles`; then, on a person's click, `GET /v1/attrition/risk` (and `/{employee_id}`), `POST /v1/anomaly/payroll`, `/attendance` and `/payroll/batch`, `POST /v1/chat`, `POST /v1/resumes/rank`, `GET /v1/forecast` and `POST /v1/pay/band`.
