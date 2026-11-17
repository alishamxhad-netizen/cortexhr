# CX-17 · Release to Production: One Live CortexHR API

| | |
|---|---|
| **Task** | CX-17, Week 4 Day 17 · Phase 4 Go-live: attrition, anomaly, chatbot, resume, pay-band and forecast behind one versioned API at a public address |
| **Code** | [`api_skeleton/app/main.py`](../api_skeleton/app/main.py) (13 endpoints under `/v1`, models loaded once) · [`schemas.py`](../api_skeleton/app/schemas.py) (Pydantic in and out) · [`settings.py`](../api_skeleton/app/settings.py) (environment variables) · [`static/index.html`](../api_skeleton/app/static/index.html) (try-it page) |
| **Release files** | [`requirements.txt`](../requirements.txt) (33 exact pins) · [`Dockerfile`](../Dockerfile) · [`.dockerignore`](../.dockerignore) · [`render.yaml`](../render.yaml) · [`.github/workflows/smoke-test.yml`](../.github/workflows/smoke-test.yml) |
| **Smoke and load tests** | [`smoke_test.py`](../smoke_test.py) and [`load_test.py`](../load_test.py), standard library only; the checks live in [`smoke_checks.json`](../api_skeleton/app/static/smoke_checks.json), shared with the try-it page |
| **Tests** | [`tests/test_service.py`](../tests/test_service.py) (23) and [`tests/test_release.py`](../tests/test_release.py) (9); whole suite **434 passed** |
| **Evidence** | **Live API: https://cortexhr-api-xq7p.onrender.com** · [`cx17_smoke_live.txt`](cx17_smoke_live.txt) (live smoke test, 12 of 12) · [`cx17_load_live.txt`](cx17_load_live.txt) (100 callers, live) · [`figures/cx17_phone_smoke.jpg`](figures/cx17_phone_smoke.jpg) (from my phone, 12 of 12) · [`cx17_smoke_free_plan_local.txt`](cx17_smoke_free_plan_local.txt) (smoke test at free-plan limits, before deploying) · [`cx17_load_test.md`](cx17_load_test.md) (100 callers at once) · [`cx17_test_results.txt`](cx17_test_results.txt) |

**Result:**
* **Live since 17 November 2026** at **https://cortexhr-api-xq7p.onrender.com** (Render Free, Singapore, built from commit `d5c082e` = PR #20): 12 of 12 smoke checks from my laptop, from my phone and from GitHub Actions; 100 callers at once: 300 of 300 answered, and the service stayed up.
* **One API for all six models:** 13 endpoints under `/v1`, every one with Pydantic input and output. The models load once at start-up, and `/v1/health` proves it (`load_counts` = 1 each).
* **Ready for the free plan:** run from exactly the image's files and the pinned libraries, limited like Render Free (0.1 CPU, 512 MB, read-only, non-root), it was ready in 31 s, used 214 MB and passed 12 of 12 smoke checks.
* **100 callers at once:** the CPU breaks first, as I guessed. Every request was answered and memory stayed flat, but the health check got stuck in the queue; two changes fixed it.

| Checklist | Result |
|---|---|
| `/v1/health` and every model endpoint work on the live address | ✅ https://cortexhr-api-xq7p.onrender.com: `/v1/health` ok (0.17.0, commit `d5c082e`, every model loaded once), and the smoke test's 12 calls reach every model (sections 4, 11) |
| Smoke test passes against the live URL | ✅ `smoke_test.py` calls `/v1/health` and one real prediction from each model, plus 2 safety refusals and the try-it page: **12 of 12 live in 6.8 s** from my laptop, 12 of 12 in 3.5 s from my phone, and a passing GitHub Actions run (section 11) |
| No secret is in the repository | None is needed: no database, no paid keys, no passwords. All 8 settings are plain environment variables, listed in `render.yaml`. A test scans every tracked file for 8 kinds of key and password (section 8) |
| Hosting choice and reason written down | **Render Free** (Docker, Singapore), compared with 6 other options on memory, sleep, build limits and price (section 5) |

## 1. The endpoint list under `/v1`
I wrote the list first (it is in the [README](../README.md#endpoints-v1)), with these rules:
* **One version prefix, `/v1`.** A change that breaks callers would go to `/v2`, while `/v1` keeps working. `X-API-Version` (now `0.17.0`) says which build answered.
* **One group per model:** `/v1/anomaly`, `/v1/chat`, `/v1/attrition`, `/v1/resumes`, `/v1/pay`, `/v1/forecast`, plus `/v1/health`.
* **POST to score something new** (a payslip, resumes, a hire's experience); **GET to read a saved result** (the 2026 risk report, the saved forecast, the lists of roles and job ads).
* **Every answer names its `model_version`,** so any number can be traced to the exact model.
* **The same errors everywhere:** 422 lists each bad field in plain words; 401 not signed in, 403 not allowed, 404 unknown id (with the valid choices), 413 over 2 MB, and an unexpected crash returns JSON with a `request_id` that is also in the log.

| Model | Endpoints | Who may call |
|---|---|---|
| (all) | `GET /v1/health` | anyone |
| Attendance and payroll anomalies (CX-05 to CX-08) | `POST /v1/anomaly/attendance`, `/payroll`, and their `/batch` versions | anyone |
| Chatbot (CX-09, CX-10) | `POST /v1/chat` | anyone; own records when signed in; team answers for HR and Admin |
| Attrition risk (CX-13, CX-14) | `GET /v1/attrition/risk` (list) and `GET /v1/attrition/risk/{employee_id}` | HR and Admin |
| Resume screener (CX-11, CX-12) | `GET /v1/resumes/jobs`, `POST /v1/resumes/rank` | jobs: anyone; ranking: HR and Admin |
| Pay bands (CX-15) | `GET /v1/pay/roles`, `POST /v1/pay/band` | anyone |
| Forecast (CX-16) | `GET /v1/forecast` | anyone |

**What changed from the earlier designs** (in [`docs/api_notes.md`](../docs/api_notes.md)):
* **Resumes:** 50 resumes per call, not 500. Fifty take 0.13 s on my laptop, so about 2 s at the free plan's 0.1 CPU (2 resumes took 13 ms on the laptop and 195 ms there); 500 would hold one of its 2 worker threads for about 20 s. Only the 10 job ads for now: CX-12 requires a new ad to be checked for gender-coded words before it becomes the yardstick.
* **Pay band:** open to anyone, where the design said HR, Admin and hiring managers. The answer depends only on job inputs and is the same whoever asks, and the try-it page needed one model a visitor can call without signing in. In a company that keeps its bands confidential, the page would sit behind sign-in and the 403 would come back.
* **Forecast:** open to anyone (designed: every signed-in role). It holds totals only, no person.
* **New: the risk list** (`GET /v1/attrition/risk?band=High&department_id=D04`), so HR can see who to talk to first, highest score first, without asking for people one by one.

## 2. Every model behind Pydantic input and output
* **Inputs refuse what they should never get.** Every request model has `extra="forbid"`, so an unknown field is a 422, not silently ignored. The pay band goes further: gender, age, a career gap, religion, date of birth and 10 other personal fields get their own message, *"gender is never used: a band depends only on the role, its level and prior experience"*. Resumes are masked on the server (name, contact details, city, employers, college tier), so a caller cannot slip a protected detail into a score.
* **Outputs have a fixed shape.** `response_model` on every endpoint means the API cannot accidentally return an extra column (such as an internal score); FastAPI drops anything not in the model. The risk band is a `Literal["High", "Medium", "Low"]`; scores have bounds.
* **The docs write themselves:** `/docs` lists every endpoint, field, limit and example from the same models.

## 3. Loaded once at start-up, with pinned library versions
* **Once:** FastAPI's `lifespan` loads the two anomaly detectors, the chat model, the 2026 risk report (with each person's drivers), the resume ranker, the pay-band model and the forecast, then builds the chatbot's services from them. `/v1/health` shows `load_counts` = 1 for each, and a test calls endpoints many times and checks the count never moves.
* **How long:** about 2 s on my laptop. At 0.1 CPU, 31 s from start to ready, of which the models are 12.7 s (the rest is importing pandas, scikit-learn, LightGBM and SHAP). Render allows 15 minutes for a new deploy to pass its health check, so that is fine. **Live:** the models loaded in 10.3 s.
* **Memory:** 214 MB of the free plan's 512 MB in the rehearsal, and 221 MB after 100 callers at once; **live** 195-203 MB, 212 MB at the peak of 100 callers. Requests add almost nothing, because they share the loaded models (section 7).
* **Pinned:** `requirements.txt` lists the 11 libraries the code imports and the 22 they bring with them, each at the exact version the 434 tests ran with (`==`). A fresh Python 3.13 environment from that file installs exactly those versions, and `pip check` finds no conflict. Without the pins, a rebuild next month could pull a new scikit-learn that cannot read the saved models.
* **Runtime only:** the image does not install statsmodels, matplotlib, Jupyter or pytest; `requirements-dev.txt` adds them for notebooks and tests. A test starts the API with statsmodels and matplotlib blocked, to prove the live service never needs them.

## 4. The smoke test
`python smoke_test.py <address>` runs 12 checks and prints PASS / FAIL with the time of each:

| Check | What it proves |
|---|---|
| health | the service is up; 430 risk rows, 10 jobs, 47 roles and 84 forecast rows loaded; each model loaded once |
| anomaly: attendance / payroll | a real flagged month (`IMPOSSIBLE_HOURS`) and a real flagged payslip (`GROSS_ABOVE_NORM`, over Rs 5 lakh at risk) |
| chat: policy question / signed-in question | an FAQ answer, and an employee's own leave balance from the HR system |
| attrition: one employee / employee refused | HR gets a risk row with a human-review note; an employee asking gets 403 |
| resumes: rank two | a data-analyst resume ranks above a cook's for the analyst job |
| pay band: R002, 4 years / gender refused | the model's saved answer (Rs 4.6 / 5.1 / 5.65 lakh); sending gender gets a 422 |
| forecast: company headcount | 6 months, March 2027 = 449.2 inside its 80% range |
| try-it page | the page loads and shows the "AI-generated, for human review" label |

* **One list, three ways to run it:** the checks live in `smoke_checks.json`, read by `smoke_test.py` (laptop or GitHub Actions) and by the try-it page's *Is everything working?* button (any phone browser).
* **It waits for a sleeping service:** on the free plan the first call can take about a minute, so it retries `/v1/health` for up to 4 minutes before starting, and says so.
* **Standard library only** (no `pip install` needed). Exit code 0 = all passed, 1 = a check failed, 2 = unreachable, so a script or GitHub Actions can tell them apart. `--save` writes the output to a file.

At free-plan limits ([`cx17_smoke_free_plan_local.txt`](cx17_smoke_free_plan_local.txt)):
```
CortexHR smoke test -> http://127.0.0.1:10010
  (the service was asleep: it took 30 s to wake up)
  PASS  health                       service                  200     101 ms
  PASS  anomaly: attendance          iforest-attendance-1.0   200     806 ms
  PASS  anomaly: payroll             iforest-payroll-1.0      200    1498 ms
  PASS  chat: policy question        chat intent              200     195 ms
  PASS  chat: signed-in question     chat + HR service        200     107 ms
  PASS  attrition: one employee      attrition-v2             200      94 ms
  PASS  attrition: employee refused  safety                   403       3 ms
  PASS  resumes: rank two            resume-rank-1.1          200     199 ms
  PASS  pay band: R002, 4 years      pay-band-1.0             200       5 ms
  PASS  pay band: gender refused     safety                   422      92 ms
  PASS  forecast: company headcount  headcount-flow-1.0       200       4 ms
  PASS  try-it page                  page                     200      94 ms
12 of 12 checks passed in 3.2 s | API 0.17.0 (production), commit local, memory 214 MB | 2026-11-17 05:09 (UTC+0000)
```

## 5. Hosting: the comparison and my choice
Checked on 17 November 2026 on the providers' own pages. Prices per month.

| Option | Memory limit | Sleep behaviour | Build limits | Price per month | Fits CortexHR? |
|---|---|---|---|---|---|
| **Render Free** (chosen) | 512 MB, 0.1 CPU | sleeps after 15 min without traffic; about 1 min to wake | Hobby workspace: 500 build minutes and 5 GB bandwidth a month; 750 free instance hours | **$0**, no card to start | ✅ Docker from GitHub, Singapore, health checks, logs |
| Render `0.5c-512mb` | 512 MB, 0.5 CPU | always on | same | $7 | ✅ the upgrade path |
| Koyeb Free | 512 MB, 0.1 vCPU, 2 GB disk | scales to zero after 1 h without traffic | one free service per organization | $0, but their FAQ says a card is required (with a $29 hold) | ⚠️ Frankfurt or Washington only; card |
| Railway Free | 0.5 GB, 1 vCPU per service | not stated | 10-min build timeout | $1 of usage a month after a 30-day $5 trial; Hobby $5 | ❌ $1 buys about 100 MB of memory for a month; we use about 200 MB |
| Fly.io | 256 MB to 1 GB (shared CPU) | can stop idle machines | | no free tier: a $1 trial for 7 days, then a card (bills under $5 are waived); 512 MB always on $3.69 | ❌ card |
| Google Cloud Run | you choose | scales to zero (a cold start after idle) | | 2 million requests a month free | ⚠️ billing account (sign-up asks for a card), more setup |
| Hugging Face Spaces (CPU Basic) | 16 GB, 2 vCPU | sleeps when unused | | free hardware, but Docker Spaces need PRO ($9) since July 2026 | ❌ not free for Docker |

**Why Render Free, with evidence:**
1. **Free without a card**, the only option here that is: nothing to pay or cancel for a training project.
2. **It builds my `Dockerfile` from GitHub on every push to `main`.** The live service is always the reviewed, merged code, never files from my laptop.
3. **Memory fits:** I measured 214-221 MB of the 512 MB at its CPU limit before deploying, and about 200 MB live (section 3).
4. **Singapore** is its nearest region to India.
5. **Safe deploys:** Render waits for `/v1/health` to pass before a new version takes traffic; a deploy that fails it is cancelled and the old version keeps serving.

**What it costs:** 0.1 CPU queues requests in a burst (section 7), and the service sleeps after 15 quiet minutes, so the first visit after that waits about a minute. For a demo with fictional data, that is acceptable.

**My decision about paying:** I stay on Free for the training demo, where a minute's wake-up hurts nobody. If HR staff relied on it during the working day, a pause would hurt real users, so I would move to Render's always-on `0.5c-512mb` plan, **$7 a month**: no sleep and 5 times the CPU (my estimate from the rehearsal: the 100-caller burst would take about 15 s instead of 72 s). It is one line in `render.yaml` (`plan: 0.5c-512mb`), a small and normal cost next to the time of the people waiting.

Sources: [Render free plan](https://render.com/docs/free) · [Render pricing](https://render.com/pricing) · [Render plan names (Aug 2026)](https://render.com/docs/compute-plans-update.md) · [Render health checks](https://render.com/docs/health-checks) · [Koyeb instances](https://www.koyeb.com/docs/reference/instances) · [Koyeb pricing FAQ](https://www.koyeb.com/docs/faqs/pricing) · [Railway pricing](https://railway.com/pricing) · [Fly.io pricing](https://docs.fly.io/about/pricing) · [Cloud Run pricing](https://cloud.google.com/run/pricing) · [Google Cloud free tier](https://docs.cloud.google.com/free/docs/free-cloud-features) · [Hugging Face Spaces](https://huggingface.co/docs/hub/en/spaces-overview) · [HF forum, 8 July 2026](https://discuss.huggingface.co/t/docker-sdk-now-marked-as-paid-when-creating-a-new-space/177580)

## 6. Deploying from GitHub, and the try-it page
* **`render.yaml` (a Render Blueprint)** describes the service: Docker, free plan, Singapore, branch `main`, health check `/v1/health`, deploy on every commit, and the 7 `CORTEXHR_*` settings. Creating it in Render is *New + → Blueprint → this repository → Apply*; there is nothing to type by hand that is not in the repository.
* **The `Dockerfile`:** Python 3.13 slim, plus `libgomp1` (the OpenMP library LightGBM needs on Linux); installs only `requirements.txt` before copying the code, so a code change does not reinstall the libraries; copies only what the API needs (the package, the API, `models/`, the mock HR data and the CSVs); runs as a normal user, not root; one process on the `PORT` Render gives.
* **`.dockerignore`** keeps the answer keys (`04_Validation_Vault`), `.git`, `.env`, notebooks, tests and reports out of the image.
* **Rehearsed before deploying:** the exact files the `Dockerfile` copies, a fresh Python 3.13 environment from `requirements.txt` and the `render.yaml` settings, in a container limited like the free plan (0.1 CPU, 512 MB, read-only filesystem, non-root): 12 of 12 checks. The image itself is built by Render from GitHub.
* **The try-it page** (`/`, [`index.html`](../api_skeleton/app/static/index.html)): pick a role (grouped by department, with its band) and years of experience, and see the recommended low / mid / high, the role's band as a bar and the note, under an "AI-generated, for human review" label. No sign-in and no API docs needed. The form only accepts 0-45 years; anything the API refuses is shown as *"Please check: …"* with its reason; while a sleeping service wakes, the status says *"waking up… (free plan, about a minute)"*. Light and dark mode. Its second card, *Is everything working?*, runs the 12 smoke checks from whatever device opened it. Checked in a phone-sized browser (iPhone 13) and on a desktop: no sideways scrolling, 12 of 12.
* **The phone smoke test** also works from the GitHub app: *Actions → Smoke test (live API) → Run workflow* runs `smoke_test.py` against the live address. The workflow can only read the repository, and passes the address as an environment variable, never pasted into the shell command.

## 7. Think for yourself: what breaks first if 100 people call it at once?
Full write-up: [`cx17_load_test.md`](cx17_load_test.md).

**My guess, written before testing:** the CPU, not the memory. 300 requests need about 6 s of CPU, which is a minute at 0.1 CPU, so requests queue for tens of seconds, the late ones may time out, chat queues most (it answers one turn at a time), memory stays around 230-260 MB, and Render's 5-second health check fails in the queue.

**The test:** `load_test.py` starts 100 simulated users at the same moment, each making 3 requests across the models (300 requests): first against the API at free-plan limits on my side (runs 1-6), then against the live service.

| Run | Worker threads | Finished in | Failed | Health check: median / slowest | All requests: median / slowest | Memory |
|---|---|---|---|---|---|---|
| 1. as first built | 40, health in the same queue | 79.6 s | 0 of 300 | 16.2 s / 23.6 s | 25.4 s / 44.9 s | 234 → 257 MB |
| 2. health made `async` | 40 | 82.1 s | 0 | 4.7 s / 18.4 s | 23.8 s / 52.9 s | 231 → 245 MB |
| 5. | 2 | 72.8 s | 0 | 0.5 s / 1.8 s | 22.6 s / 31.2 s | 232 → 239 MB |
| 6. shipped: run 5 again with the final files | 2 | 71.7 s | 0 | 0.6 s / 1.9 s | 22.4 s / 37.0 s | 215 → 221 MB |
| **Live on Render, 17 Nov 14:10** ([output](cx17_load_live.txt)) | **2** | **50.4 s** | **0** | **0.8 s / 3.4 s** | **16.3 s / 21.2 s** | **197 → 203 MB** (peak 212) |

(runs 3 and 4, with 8 and 4 threads, are in the write-up)

* **Right:** the CPU broke first; memory stayed flat; chat queued the most.
* **Wrong:** nothing timed out and nothing failed. The queue was slow, not broken.
* **The real danger was the health check.** Stuck 16-24 s behind model calls, it would have failed Render's 5-second limit, and Render restarts an instance that keeps failing, in the middle of the burst (30 s of start-up, making it worse). Fixed by making `/v1/health` `async` (it no longer waits for a worker thread) and running 2 worker threads instead of 40 (`CORTEXHR_THREADS=2`): on a tenth of a CPU, 40 threads only fight over it.
* **Live was faster than my rehearsal:** the burst took 50 s instead of 72 s and the median wait was 16 s instead of 22 s, so Render's free instance gave more CPU than the hard 0.1-CPU limit I tested with. The rehearsal was the pessimistic case, which is the safe way round.
* **Live, the health check stayed inside Render's 5 seconds** (3.4 s at worst, measured from my laptop, so including the trip to Singapore), but with less room than in the rehearsal: something for the CX-18 monitoring to watch.
* **What a company would add:** more CPU (the $7 plan), a limit that answers "busy, try again" (503) instead of queueing without end, and a shared chat memory (such as Redis) before running more than one copy.

## 8. Secrets and safety
* **No secret exists to leak:** no database, no paid model API, no passwords. The 8 settings (section in the README) are plain values, all visible in `render.yaml` and in `/v1/health`. If one is ever needed, it goes into Render's dashboard and is marked `sync: false` in `render.yaml`, never committed.
* **A test keeps it that way:** `test_no_secret_is_in_the_repository` scans every tracked file for private keys, AWS, GitHub, Hugging Face, OpenAI / Anthropic, Render and Slack tokens, and `password = "..."`-style lines, and a second test checks the scanner catches fake ones (and not scikit-learn's `sk-toggleable` CSS in the notebooks).
* **The answer keys never leave my computer:** `04_Validation_Vault` is in `.gitignore` and `.dockerignore`.
* **Logs** record the method, path, status, time and request id; never a request body, so no chat message or resume text.
* **Limits:** 2 MB per request, 1,000 rows per batch, 50 resumes per ranking, 1,000 chat sessions in memory.
* **Signing in is a demo, not security:** `X-Demo-User` says who is calling and anyone can type any id. With fictional data that is fine; with real HR data, real sign-in comes first.

## 9. The chatbot now answers from the real models
Until CX-16 the chat's attrition, forecast and salary answers came from the kit's sample outputs. The API now gives it the CX-14 risk report, the CX-16 forecast and the CX-15 pay-band model, and each reply names the model version. For example, *"how many high risk employees in sales"* now answers *"1 of 45 employees in Sales (2%) is in the high-risk band (company: 10%) … (Model attrition-v2, scores as of 30 September 2026.)"*, where the kit's sample said 4 of 45.

## 10. Limits
* **Free-plan speed:** a 100-caller burst waits a median of 16 s live (22 s in the stricter rehearsal); the first visit after 15 quiet minutes waits about a minute.
* **Chat memory is in the process:** a restart, a sleep or a new deploy forgets open conversations.
* **Saved results:** the risk report and forecast are served as computed; new employees or months need the notebooks re-run and a new deploy (CX-18 monitors drift to say when).
* **Demo sign-in and an open browser setting** (`CORTEXHR_CORS_ORIGINS=*`) until the console exists (CX-19).
* **The 2 MB limit reads the `Content-Length` header;** an upload without it is limited only by the schema limits above.
* **Render Free is not meant for production** (Render's own words), and its 5 GB of monthly bandwidth suspends free services when used up, if no card is on file. Our answers are a few kilobytes each.

## 11. Live evidence (17 November 2026)
Deployed with the Render Blueprint from `main` after PR #20 was merged: Render built the `Dockerfile` from GitHub, and `/v1/health` reports the commit it runs (`d5c082e`).

| Evidence | Where | Result |
|---|---|---|
| Live API link | **https://cortexhr-api-xq7p.onrender.com** (also in the README's *Live demo*) | ✅ `/v1/health`: ok, 0.17.0, production, commit `d5c082e`, every model loaded once, models loaded in 10.3 s, 200 MB |
| Smoke test against the live URL, from my laptop | [`cx17_smoke_live.txt`](cx17_smoke_live.txt) | ✅ 12 of 12 in 6.8 s |
| Smoke test from my phone (the try-it page's *Run the smoke test* button) | [`figures/cx17_phone_smoke.jpg`](figures/cx17_phone_smoke.jpg) | ✅ 12 of 12 in 3.5 s, 14:12 |
| 100 callers against the live service | [`cx17_load_live.txt`](cx17_load_live.txt) | ✅ 300 of 300 in 50.4 s, median 16.3 s, still up after the burst |
| GitHub Actions smoke run | [*Actions → Smoke test (live API)*](https://github.com/alishamxhad-netizen/cortexhr/actions/workflows/smoke-test.yml) | ✅ run #1 passed in 32 s (started by hand on `main`); it can be run again any time, also from the GitHub phone app |

Live, each check takes 0.3-0.5 s even when the work is tiny (the forecast is a table lookup: 4 ms in the rehearsal, 401 ms live), so most of that time is the trip to Singapore and back through Render's proxy; the smoke test opens a new secure connection for every call. A phone's browser keeps one connection open between checks, which is likely why the same 12 checks took 3.5 s there (about 0.13 s each for the small ones) instead of 6.8 s.

```
CortexHR smoke test -> https://cortexhr-api-xq7p.onrender.com
  PASS  health                       service                  200     573 ms
  PASS  anomaly: attendance          iforest-attendance-1.0   200    1127 ms
  PASS  anomaly: payroll             iforest-payroll-1.0      200    1182 ms
  PASS  chat: policy question        chat intent              200     306 ms
  PASS  chat: signed-in question     chat + HR service        200     457 ms
  PASS  attrition: one employee      attrition-v2             200     411 ms
  PASS  attrition: employee refused  safety                   403     453 ms
  PASS  resumes: rank two            resume-rank-1.1          200     468 ms
  PASS  pay band: R002, 4 years      pay-band-1.0             200     510 ms
  PASS  pay band: gender refused     safety                   422     522 ms
  PASS  forecast: company headcount  headcount-flow-1.0       200     401 ms
  PASS  try-it page                  page                     200     332 ms
12 of 12 checks passed in 6.8 s | API 0.17.0 (production), commit d5c082e, memory 195 MB | 2026-11-17 14:09 (UTC+0530)
```

## 12. Tests (evidence: [`cx17_test_results.txt`](cx17_test_results.txt))
`python -m pytest` → **434 passed** (32 new). On the oldest supported versions (pandas 2.2.3, scikit-learn 1.7.2, FastAPI 0.115): 431 passed, 3 skipped (two compare saved models across scikit-learn versions, as before; one checks the exact pins, which only applies in the pinned environment).
* `tests/test_service.py` (23): every model loaded once; the smoke test passing in-process; every `/v1` endpoint in the README; the pay band's saved answer; 5 protected details refused; bad pay inputs; resumes for HR and Admin only, masked (a twin with a personal header scores the same); the risk list (43 High, sorted, filtered, 401 / 403 / 422); the forecast; the chat answering from the real models; settings from environment variables; the HR system in-process unless a URL is set; request ids; an unexpected error answered as JSON with its id in the log; the health check never waiting for a thread; the try-it page and its checks.
* `tests/test_release.py` (9): 33 exact pins equal to the installed versions; the API starting without statsmodels or matplotlib; the `Dockerfile`; `.dockerignore`; the Render Blueprint's settings are valid; the workflow is safe; no secret in any tracked file, and the scanner catches fakes.

## 13. Be ready to explain
* **Why load the models at start-up and not per request?** Loading takes 12.7 s at 0.1 CPU; per request it would take that long every time and multiply memory. Once, they are shared by every request.
* **Why pin exact versions?** A saved scikit-learn or LightGBM model is tied to the library version that wrote it; an unpinned rebuild could install a newer one that refuses to load it, or scores differently.
* **Why is `/v1/health` `async` and the others not?** The others do CPU work, and FastAPI runs them in worker threads so they do not block each other. Health only reads values in memory, so it can run on the event loop and never wait behind them.
* **Why 2 threads and not 40?** The free plan has a tenth of a CPU. More threads do not create CPU; they split the same CPU into more slices, so everything finishes later.
* **Why Docker and not Render's Python runtime?** The `Dockerfile` pins Python 3.13 and the system library LightGBM needs, and the same image runs anywhere.
* **What happens on the first visit after a sleep?** Render starts the container (about a minute, including our 31 s start-up); the smoke test waits up to 4 minutes for health.
* **How would you know the live version?** `/v1/health` shows `release.commit` (Render's commit id) and `api_version`, and every response has `X-API-Version`.
