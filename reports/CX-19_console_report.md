# CX-19 · Build the Insights Console

| | |
|---|---|
| **Task** | CX-19, Week 4 Day 19 · Phase 4 Go-live: a web console where people use risks, anomalies, the assistant, the screener and the forecast through the live API |
| **Code** | [`console/app.py`](../console/app.py) (the page, its tabs, what each button does) · [`console/api.py`](../console/api.py) (the API address from `CORTEXHR_API_URL`, time limits, friendly errors) · [`console/views.py`](../console/views.py) (cards, rupees, the forecast chart, the review label, the limits) |
| **Deploy** | [`console/Dockerfile`](../console/Dockerfile) and the second service in [`render.yaml`](../render.yaml): Render Free, built from this repository, `CORTEXHR_API_URL` = the live API |
| **Tests** | [`tests/test_console.py`](../tests/test_console.py) (22) and 3 in [`tests/test_release.py`](../tests/test_release.py); whole suite in [`cx19_test_results.txt`](cx19_test_results.txt) |
| **Evidence** | [`cx19_free_plan_check.txt`](cx19_free_plan_check.txt) (the console at free-plan limits) · rehearsal screenshots: [people at risk](figures/cx19_rehearsal_people.png), [payroll checks](figures/cx19_rehearsal_payroll.png), [phone](figures/cx19_rehearsal_phone.png), [API unreachable](figures/cx19_rehearsal_api_down.png) · **live (section 12):** https://cortexhr-console-seop.onrender.com · screenshots of 3 tabs on the live console: [people at risk](figures/cx19_live_people.png), [HR assistant](figures/cx19_live_assistant.png), [resume screener](figures/cx19_live_screener.png) · [on a phone](figures/cx19_live_phone.jpg) · [stranger and phone test](cx19_stranger_test.md) |

**Result:**
* **A console with 7 tabs:** People at risk (opens first, already filled in), Payroll checks, HR assistant, Resume screener, Forecast, Pay bands, and Help.
* **Every answer comes from the API:** the console has no model and no data of its own.
* **Every AI output starts with "AI-generated, for human review"** (tested on every tab), and every tab has a **limits** section.
* **Errors are short messages that say what to do**, never a crash or a traceback (tested for 12 kinds of failure).
* **At free-plan limits** (0.1 CPU, 512 MB) the console starts in 22 s, uses about 110 MB and works on a phone-sized screen.
* **Tried by a stranger and on a real phone** (19 Nov): he could easily understand it, but he did not notice the review label; every phone check passed.

| Checklist | Result |
|---|---|
| A stranger can use it without help | ✅ designed for it (a **Start here** first tab already filled in, one line per tab saying what it is for, example buttons, plain words, a phone layout; sections 4 and 7) and tried on 19 Nov: a stranger explored the live console on my phone, with no set tasks, and could easily understand the content and what it meant. He did not notice the review label, so it needs to stand out more ([sheet](cx19_stranger_test.md), section 12) |
| Every output carries the review label | ✅ a test runs every tab against the real API and checks the label on each AI output; the assistant's label even travels with a copied answer (section 4) |
| Errors show friendly messages | ✅ API asleep, unreachable, refusing, not found, invalid input, too large, failing, or answering something unexpected: each gives a message saying what to do, tested (section 5, [screenshot](figures/cx19_rehearsal_api_down.png)) |
| Console and API are both live | ✅ **https://cortexhr-console-seop.onrender.com**, created by Render from `render.yaml` after PR #24, connected to the live API 0.19.0 through `CORTEXHR_API_URL`; screenshots of 3 tabs and of a phone (section 12) |

## 1. Gradio or Streamlit: Gradio
* **Already installed:** the laptop's environment already had Gradio 6.30.0, so the console runs there with nothing new to install. The console pins exactly those versions (53 packages).
* **Buttons that call an API:** each button runs one Python function and updates only its outputs. Streamlit reruns the whole script on every click, which suits dashboards more than a form-and-answer console.
* **Built-in parts for these tabs:** tabs, a chat box for the assistant, examples, accordions for the limits.
* **One web app with its own health check:** the console is a small FastAPI app with Gradio mounted at `/` and `/healthz` beside it, run by uvicorn like the API.

## 2. Where it runs: a second free service on Render, from this repository
| Option | For the console | Why (not) |
|---|---|---|
| **Render Free, a second service in the same Blueprint** | ✅ chosen | Free without a card, builds a Dockerfile straight from GitHub, Singapore region, and the API is already there. A service added to `render.yaml` is created automatically: "By default, Render automatically updates affected resources every time you push Blueprint changes to your linked branch." |
| Hugging Face Spaces (Gradio's home) | no | Since July 2026 new free accounts can no longer choose the Gradio SDK on free CPU hardware (community reports; no official answer in the thread). |
| My laptop | no | Not reachable by a stranger, and off when I am. |

**What the free plan means for the console:**
* **It sleeps after 15 quiet minutes,** like the API. The first visit after a quiet spell waits for the console, then for the API (up to about two minutes in all). The page says so while it connects, and the error messages say so too.
* **Free hours:** "Render grants 750 Free instance hours to each workspace per calendar month"; the two services share them, and a sleeping service uses none.
* **The page keeps no connection open while idle.** Gradio opens a permanent "heartbeat" connection only for pages with session state, unload or streaming events. The console has none (a test checks it), so an open but unused tab does not keep the service awake.
* **Separate builds:**
  * the console rebuilds only when `console/` changes (`buildFilter: paths: console/**`), from the `console/` folder alone;
  * the API no longer rebuilds for changes to `console/`, `docs/`, `reports/`, `notebooks/` or `tests/`, which its image never copies (a test checks this). This avoids restarting the API for a console fix.

Sources: [Render free plan](https://render.com/docs/free) · [Render Blueprints](https://render.com/docs/infrastructure-as-code) · [Render build filters](https://render.com/docs/build-filters) · [Render Blueprint YAML reference](https://render.com/docs/yaml-spec) · [Hugging Face forum: Gradio SDK marked as paid for new Spaces](https://discuss.huggingface.co/t/gradio-sdk-now-marked-as-paid-when-creating-a-new-space/177619)

## 3. Calling the live API
* **The address comes from the environment variable `CORTEXHR_API_URL`.** On Render it is set in `render.yaml`; on a laptop `$env:CORTEXHR_API_URL = ...`; without it the console uses a local API on port 8000. A malformed address stops the console at start-up with a clear message (exit code 2).
* **Who calls the API:** the console's server calls it, not the person's browser. The browser only talks to the console, so the API's browser setting (CORS) does not matter here.
* **Time limits:** 15 s to connect and up to 120 s for an answer, because a sleeping free API takes about a minute to wake.
* **Request ids:** every call sends its own id (`con-…`). The API keeps it, so the console's log line and the API's log line for the same request match, and a "something went wrong" message quotes it.
* **The console holds no model and no data:**
  * a test checks that it never imports the project's models or reads the data folder;
  * its example inputs (5 records, February's payroll run, 6 resumes per job, the 10 job ads) are copies of the kit's fictional examples, written by `console/make_examples.py`;
  * a test checks that the copies are exactly what that script produces from the kit, and that the job ads equal the API's own.

## 4. Designed for trust: labels and limits
* **The review label starts every AI output:** "🔎 **AI-generated, for human review.**", followed by the model's own note.
  * In the assistant it ends every answer, with what the bot understood and where the answer came from (*understood as "leave balance" (70% sure) · from: HR records*).
  * A follow-up says *a follow-up on "leave balance"* instead of a misleading low confidence for "and sick leave?" alone.
  * A copied chat answer carries the label too.
* **Limits on every tab,** in a collapsed section, in plain words. For example:
  * 45% means about 45 in 100 similar people left within a year in past data, not a prediction about the person;
  * reasons are drivers, not causes;
  * a flag means "worth a look", not "wrong";
  * years are shown, never scored;
  * the forecast assumes no freeze or hiring drive;
  * women's 1% like-for-like gap in past offers is reported, not corrected.
* **The demo sign-in is honest:** "**You are** (demo sign-in): anyone can choose anyone here; real HR data would need a real sign-in". The choice decides what you see; an employee never sees anyone's risk score.
* **The header shows the state of the service:** connected or not, the API's version, and the models' health from the CX-18 monitor (WATCH, details under Help). **Help** lists the model behind every tab, live from `/v1/health`.
* **Right numbers before nice ones:** "A beautiful console with wrong numbers is worse than a plain one with right numbers." The tests compare what the console shows with the API's own answer: every risk score and reason, the resume ranking and scores, every forecast value and range in the table and in the chart. The rehearsal reproduced the earlier tasks' numbers:
  * February's run: 14 flags, Rs 9,75,239 (CX-08);
  * the decimal slip: Rs 5,09,293 (CX-08);
  * R002 with 4 years: Rs 4,60,000 to Rs 5,65,000 (CX-15);
  * 43 people in the High band (CX-14);
  * headcount 442.8 → 449.2 (CX-16).

## 5. Errors: friendly messages, never a crash
| What happens | What the person reads (tested) |
|---|---|
| The API is asleep or slow (no answer in 120 s) | "The AI service took too long to answer. On the free plan it sleeps after 15 quiet minutes and needs about a minute to wake up. Please try again in a minute." |
| The API cannot be reached (or answers 502/503/504) | "The console can't reach the AI service right now. It may be waking up … or restarting after an update. Please try again in a minute." |
| Not signed in (401) | "This needs a sign-in. Choose who you are under "You are" at the top of the page." |
| An employee asks for HR data (403) | "Only HR and Admin can see this, because it is about individual people. … choose "HR manager" …" |
| Not found (404) | the API's own sentence, e.g. "EMP-9999 is not in the 2026-09-30 batch of 430 active employees." |
| Invalid input (422) | "The request has 1 problem …" and, per field, the problem and what was sent ("**gross pay**: Input should be a valid number … (you sent: a lot)") |
| Too large (413) | "That is too much to check in one go (the limit is 2 MB). Please send fewer rows at a time." |
| The API fails (500) | "Something went wrong on the AI service's side. Please try again. If it keeps happening, tell the CortexHR team and quote this reference: …" (the API's request id) |
| An answer the console did not expect, or a bug | "Something unexpected went wrong in the console. Please try again …" (the details go to the log) |

**Checked before the API is called,** so a person learns quickly and the API is not bothered:
* employee ids ("298" and "emp 298" become EMP-0298; a name gets "Type an employee id like EMP-0298");
* resumes (none, more than 50, or one too short);
* edited JSON (line and column of the mistake);
* years of experience (0 to 45);
* a department with a company-only forecast.

A test makes the API fail in three ways (unreachable, a 500, a nonsense answer) and calls every tab: each one answers with a friendly card. The test found one real bug, which was fixed: the page-load step crashed on a nonsense answer.

## 6. The tabs
* **People at risk:** band, department and how many. Cards show the id, department, score, band and the 3 reasons. "Look up one employee" shows one card.
* **Payroll checks:**
  * one button checks February 2026's whole run (418 payslips) and lists the flags by money at risk;
  * or pick one of 5 example records (a normal payslip, a decimal slip, a second payment, a normal attendance month, 19 hours a day) and press Check. "Change the numbers" shows the exact record sent, for anyone who wants to try their own.
* **HR assistant:** a chat with example questions. The answers use the records of the person under **You are**; changing **You are** starts a new conversation. The API remembers each conversation for 30 minutes.
* **Resume screener:** pick a job (its must-have and nice-to-have skills are shown), paste resumes separated by `---` or load 6 examples, and press Rank. Each card shows the score split (50 / 20 / 30), the skills found and missing, and the years (shown, never scored).
* **Forecast:** who (company or a department) and what (headcount, exits, hires, monthly attrition rate). It shows a chart, the 80% range shaded, and the same numbers in a table. Exits, hires and attrition exist for the whole company only, and the tab says so.
* **Pay bands:** a role and years of experience give a low / middle / high offer inside the role's 2026 band, with how many past hires it rests on.
* **Help:** what each tab is for and who uses it, the sign-in, the label, what to do when something goes wrong, the models in use and their health.

## 7. On a phone
* **Problem found:** in the rehearsal on a phone-sized screen (390 px), the page first laid out 870 px wide. Seven tab names in one row refused to shrink, so a phone would have zoomed out and shown tiny text.
* **Fix:** let the tab row shrink. Gradio then puts the tabs that do not fit under a **•••** button, and the intro says "On a phone, the ••• button next to the tab shows all 7 tabs".
* **Also fixed for phones:**
  * the forecast chart's title moved above the chart, so it wraps;
  * the chart's numbers are bigger;
  * the header is shorter, so the tabs appear sooner.
* **After the fixes:** the page is exactly as wide as the screen on every tab tried, and every tab is reachable ([phone screenshots](figures/cx19_rehearsal_phone.png)). The real phone test is in section 12.

## 8. At free-plan limits ([`cx19_free_plan_check.txt`](cx19_free_plan_check.txt))
The console's own files and a fresh environment from `console/requirements.txt` ran in a container limited like Render Free (0.1 CPU, 512 MB, read-only, not root):
* ready in **22.3 s**;
* **103 MB** idle, **116 MB** after clicking through every tab;
* the page connected and filled in the first tab in 5.2 s;
* every tab gave the expected answers, and the page showed no errors.

## 9. Think for yourself: which tab would a real HR manager use first? Does the console make that obvious?
**People at risk.**
* **Why:** an HR manager's most valuable action is a conversation before someone resigns. The other tabs serve other people (payroll clerks, recruiters, planners, every employee) or less frequent jobs.
* **How the console makes it obvious:** it is the first tab, it opens already filled in with the High band (no click needed), and its first line says **Start here**. Help's table says who each tab is for.
* **Not to get wrong:** the scores are for HR and Admin only, so an employee who opens the console sees "Only HR and Admin can see this" on that tab and uses the assistant instead.

## 10. The stranger test and the phone test (after the deploy)
The checklist asks for a stranger to use the console without help. That needs a real person, so it is done after the deploy, with [`cx19_stranger_test.md`](cx19_stranger_test.md):
* send the link to someone who has never seen the project;
* give them three small tasks;
* watch without helping;
* write down where they hesitated.

Anything that confuses them is a candidate for a console-only follow-up (it rebuilds only the console). The same sheet records the phone test on a real phone.

**What happened (19 Nov):** a lighter test than planned (one person, on my phone, no set tasks); results in section 12 and the [sheet](cx19_stranger_test.md).

## 11. Limits
* **Demo sign-in:** anyone can choose anyone. Real HR data would need a real sign-in, and the risk list would never be public.
* **Two sleeping services:** the first visit after a quiet spell can wait up to about two minutes; an always-on plan would remove it.
* **The data never changes:** the console shows the kit's 2026 batch, February's payroll run and the saved forecast. In a company the payroll tab would take the month's file (an upload), not an example.
* **Rehearsal screenshots** come from a copy of the API on this computer; the live screenshots are in section 12.
* **The stranger test was light:** one person, on my phone, no set tasks and not timed. It shows that the console makes sense at first sight, not that every task is easy, and it found one real problem: he did not notice the review label.
* **Gradio's own parts** (the tab overflow, the chat box) follow Gradio's design. The phone layout depends on the CSS fix above, which a future Gradio version could make unnecessary or break; the phone test would catch it.

## 12. Evidence after the deploy (19 Nov)
| Evidence | Where | Result |
|---|---|---|
| **Console link** | **https://cortexhr-console-seop.onrender.com** | ✅ live since 19 Nov, created by Render from `render.yaml` after PR #24 (merge `9f03ec0`). Its health check answers `console-1.0.0`, talking to `https://cortexhr-api-xq7p.onrender.com` |
| **Screenshots of 3 tabs** on the live console | [people at risk](figures/cx19_live_people.png) · [HR assistant](figures/cx19_live_assistant.png) · [resume screener](figures/cx19_live_screener.png) | ✅ "Connected to the CortexHR API 0.19.0"; the risk list and the assistant's answer show the review label (the screener screenshot starts just below its label line) |
| Phone test on a real phone | [phone screenshots](figures/cx19_live_phone.jpg) · [sheet](cx19_stranger_test.md) | ✅ the page fits the screen; the ••• button opens the other 5 tabs (People at risk and HR assistant show beside it); the risk cards, the HR assistant (typing, Send, the answer not hidden by the keyboard) and the forecast chart and table work and are readable |
| A stranger uses it without help | [`cx19_stranger_test.md`](cx19_stranger_test.md) | ✅ on my phone, with no set tasks: he explored the tabs on his own and could easily understand the content and what it meant. He did not notice the review label (below) |

**What the live screenshots show:**
* **People at risk** (HR manager): the header says "Connected to the CortexHR API 0.19.0 · model health WATCH". The list starts with the label and the model's note, then "43 people in the High band in all departments", led by EMP-0599 (Marketing, 45%) with three reasons. These are the same people and numbers as the API's 2026 report (CX-14).
* **HR assistant** (Employee, Sasi Shetty): "Show my payslip for September" got the September 2026 payslip, net pay Rs 91,974, ending with "AI-generated, for human review · understood as "payslip status" (94% sure) · from: HR records".
* **Resume screener** (HR manager): Data Analyst (J03) with the 6 example resumes. The ranking runs from R6 (87 / 100, all 5 must-have skills) to R2 (14 / 100, 1 of 5), each with the skills found and missing and the years shown but not scored.
* **Phone:** the page is as wide as the screen; the tabs that do not fit sit under •••, as the page says.

**What the stranger test found:** the console made sense to a first-time user, but **the review label did not reach him**: it is on every AI answer, yet he did not notice it. The label is there so that people check before acting, and a label nobody sees does not do that. Next improvement: make it stand out (for example a coloured box at the top of each answer instead of a bold line). Not changed yet.

![The live console: People at risk](figures/cx19_live_people.png)

![The live console on a phone: the top of the page, and the ••• menu with the other tabs](figures/cx19_live_phone.jpg)

## 13. Tests (evidence: [`cx19_test_results.txt`](cx19_test_results.txt))
* **The API address:**
  * from `CORTEXHR_API_URL`, with the trailing slash removed and a local default;
  * malformed addresses refused;
  * `python -m console` stops with exit code 2 and says why.
* **Friendly errors:**
  * every API failure (401, 403, 404, 413, 422, 500, 503) and network failure (timeout, refused, cut off, not JSON) becomes a message without a traceback or raw JSON;
  * a 422 names the field and what was sent;
  * with the API down, failing or answering nonsense, none of the 9 handlers crashes.
* **Every tab against the real API, in the same process:**
  * **People at risk:** the API's ids, scores and reasons, in order; item 10 keeps its reasons; the department filter; an employee is refused; a lookup by "599"; the API's not-found sentence.
  * **Payroll checks:** the payroll run (418 / 14 / Rs 9,75,239), the decimal slip (Rs 5,09,293), a normal payslip, impossible hours, broken JSON, a 422 shown field by field.
  * **HR assistant:** the leave balance and its follow-up, a refused colleague's pay, an HR question, empty and too-long messages, safe session ids.
  * **Resume screener:** the API's ranking and scores, the label shown once, an employee refused, and the checks on count and length.
  * **Forecast:** every value and range in both the table and the chart, a department, a company-only metric explained without asking the API, the attrition rate in %.
  * **Pay bands:** R002 with 4 years (Rs 4,60,000 to Rs 5,65,000).
  * **The page connects:** API version, model health, all 7 model versions, 47 roles.
* **The review label on every AI output** (9 outputs).
* **The page:**
  * the tabs in order, opening on People at risk;
  * no session state and no heartbeat, so the host can sleep;
  * `/healthz` answers, and the page loads.
* **Thin client:** the examples are the kit's and equal the API's job ads; the 10 department names equal the API's; no model or data import.
* **Display helpers:** rupees in Indian grouping, months, whole numbers, item indentation, the label not repeated, chat lines.
* **Release** (`test_release.py`):
  * the console's 53 pins agree with the API's shared pins;
  * the console Dockerfile is small, not root and has no models, and its `.dockerignore` is right;
  * `render.yaml` runs the console next to the API, with the build filters.

## 14. Be ready to explain
* **Why does the console call the API from its server, not the browser?** The browser then needs to know only the console. The API address stays a setting, and there is one place for time limits, error messages and request ids.
* **How does the console know the API's address?** From `CORTEXHR_API_URL`: on Render it is set in `render.yaml`, on a laptop it is set in the shell. It is never written in the code.
* **What makes an error message "friendly"?** It says what happened and what to do next, in the person's words, and never shows a traceback. "Try again in a minute" for a sleeping service; "choose HR manager" for a permission problem; the field and the value for bad input.
* **Why is People at risk the first tab?** It is what an HR manager acts on first, so the console opens there, already filled in.
* **Why no session state in Gradio?** It would keep a connection open from every open page, so the free service would never sleep and would use up the free hours. The chat's memory lives in the API instead, keyed to the page.
* **Why does a follow-up not show "25% sure"?** The bot's confidence on "and sick leave?" alone is low because the topic comes from the previous question. Showing it would make a correct answer look doubtful, so the console says it is a follow-up.
