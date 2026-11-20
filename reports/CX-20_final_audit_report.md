# CX-20 · Model Cards, Final Audit and Handover

| | |
|---|---|
| **Task** | CX-20, Week 4 Day 20 (20 Nov 2026) · Phase 4: document every model honestly, re-check everything, release v1.0.0 |
| **Model cards** | [`docs/model_cards/`](../docs/model_cards/README.md): a card for each of the 8 models, each with the template's 9 parts |
| **Release** | [`RELEASE_NOTES.md`](../RELEASE_NOTES.md) · tag `v1.0.0` · package and API version 1.0.0 |
| **Architecture** | [`docs/architecture.png`](../docs/architecture.png) (source [`architecture.mmd`](../docs/architecture.mmd)) |
| **Code** | [`evaluate_all.py`](../evaluate_all.py) (re-run every evaluation) · [`live_check.py`](../live_check.py) (live service vs repository) · [`cortexhr/fairness.py`](../cortexhr/fairness.py) (attrition gaps by group) · [`notebooks/20_model_cards.ipynb`](../notebooks/20_model_cards.ipynb) |
| **Tests** | [`tests/test_handover.py`](../tests/test_handover.py) (11) and 2 in [`tests/test_fairness.py`](../tests/test_fairness.py); whole suite **492 passed** |
| **Evidence** | [every evaluation re-run](cx20_evaluation_rerun.md) · [attrition fairness](cx20_attrition_fairness.md) · [chart](figures/cx20_attrition_by_age.png) · [live check](cx20_live_check.txt) · [live smoke test](cx20_smoke_live.txt) (section 4) |

**Result:**
* **Every model is documented.** The cards say what each model is for and must never be used for, what data and method it uses, its metrics against the kit's baselines, one worked example, what was tested for fairness, and where it fails.
* **Every evaluation was re-run.** All 17 notebooks were run again in a fresh copy of the repository. Every table and number they write came out the same.
* **The live service gives the same answers as this repository:** 125 of 125, including all 430 risk scores and all 84 forecast rows (section 4).
* **The audit found three things,** all now documented:
  1. The model registry called the live attrition model a "challenger".
  2. `attrition-v2` scores women and people aged 35-44 about 2 points below comparable colleagues.
  3. Three chat example files showed old wording.
* **One model I would not release yet:** attrition risk, for named employees (section 7).

| Checklist | Result |
|---|---|
| Every model has a model card | ✅ 8 cards with all 9 parts of `MODEL_CARD_TEMPLATE.md`. A test checks that every model the API serves, and every entry in `models_info.json`, has exactly one card (section 1) |
| Numbers match the live service | ✅ **125 of 125** answers the same between the live API (1.0.0, commit `e2d0d0a`) and this repository's API, and all 430 risk scores and 84 forecast rows equal the CX-14 and CX-16 reports ([output](cx20_live_check.txt); section 4) |
| Release notes written | ✅ [`RELEASE_NOTES.md`](../RELEASE_NOTES.md): what is included, what is not, known limits, how to check. `v1.0.0` is tagged after the live check (section 6) |
| Demo recorded and link tested | recorded after the release: a 5-minute video on the live console (the consolidated report carries the link) |

## 1. Model cards (evidence: [`docs/model_cards/`](../docs/model_cards/README.md))

| Model | Version | Status | Headline from its card |
|---|---|---|---|
| Attrition risk | `attrition-v2` | in use (HR and Admin) | ROC-AUC 0.718 ± 0.021 (benchmark 0.713); about 0.68 on real rows; a gender and an age gap (section 5) |
| Attrition baseline | `attrition-v1` | baseline, not served | ROC-AUC 0.712 ± 0.022; leans on an age stand-in |
| Attendance anomalies | `iforest-attendance-1.0` | in use | precision 0.605, recall 1.000 (benchmark 0.403 / 0.593) |
| Payroll anomalies | `iforest-payroll-1.0` | in use | precision 0.493, recall 1.00 (benchmark 0.223 / 0.41); money at risk within 0.2% |
| HR assistant | `chat-intent-1.0` | in use | test accuracy 0.788; 48 of 48 refusals with 0 data calls |
| Resume screener | `resume-rank-1.1` | in use (HR and Admin) | 48 of 48 top-5 hits, NDCG@5 0.968; twin gap 0.00 in 250 comparisons |
| Pay bands | `pay-band-1.0` | in use | MAE Rs 65,123 (baseline Rs 67,127); gender gap +0.03 points (history −1.38) |
| Headcount forecast | `headcount-flow-1.0` | in use | 31 windows MAE 5.7 (baseline 9.2); lost the official 6-month test (8.9 vs 4.3) |

* **How they were written:** every number comes from the report and notebook of the task that built the model (linked in each card). Two numbers had never been computed, so [`notebooks/20_model_cards.ipynb`](../notebooks/20_model_cards.ipynb) adds them:
  * attrition-v1's drivers;
  * the attrition models' gaps by gender and age.
* **The template's "Metrics" line** names ROC-AUC, PR-AUC and the High band, which fit attrition. Every other card uses its own task's measure (precision and recall, top-5 hits, MAE) next to the kit's or the task's baseline.
* **The monitor** (`monitor-1.0`) is not a model, so it has no card. The index points to its CX-18 report.

## 2. One architecture picture

![CortexHR v1.0.0 architecture](../docs/architecture.png)

Three stages:
1. **Built offline in this repository:** data → notebooks and package → versioned models and the evidence.
2. **Shipped from GitHub:** every push to `main` updates the two Render services from `render.yaml`.
3. **Watched and used:**
   * the API loads every model once;
   * the console calls it from its own server;
   * the monitor runs at start-up and every 6 hours;
   * people use the console from a browser or a phone.

The vault sits offline: opened only after each task, only to measure, and never deployed.

## 3. Every evaluation re-run (evidence: [`cx20_evaluation_rerun.md`](cx20_evaluation_rerun.md))

**How:** `python evaluate_all.py --vault <vault>`
1. It copies the repository into a temporary folder and puts the vault's answer keys in that copy only.
2. It runs every notebook from top to bottom, as a person would.
3. It compares each file a notebook writes with the committed one. Line endings, timing columns and the time of the run are left out; charts are compared pixel by pixel.

Nothing in the repository changes.

**Result** (run on 20 Nov 2026 at 00:28 India time, 18:58 UTC on the 19th): **all 17 notebooks ran without an error. Every table and every number they write came out the same.** The only differences are drawings:

| What differed | Files | Why | Action |
|---|---|---|---|
| Charts drawn in October (CX-01 to CX-07) | 16 | They come out in a different font today (7-13% of pixels differ, same sizes give or take 2 pixels). The tables next to them are identical | kept as committed |
| The SHAP summary chart (CX-14) | 1 | SHAP draws its dots in a random order, so 1.3% of pixels move | kept as committed |
| `cx07_friend_test.md` | 1 | the notebook writes a blank form; the committed copy holds the friend's answers (CX-07) | kept as committed |

**Updated before this run** (the first re-run found them):
* `cx09_example_conversations.md`, `cx10_multi_turn_chats.md`, `cx10_sample_dialogues.md`. The bot's wording changed in later tasks:
  * since CX-10, a personal question without a sign-in gets "Please sign in first";
  * since CX-17, the notebook's own sample answers say "kit sample" instead of "demo baseline".
* No number in them changed. They now match what their notebooks write today.
* The CX-09 and CX-10 reports still describe the bot as it was on those days.

## 4. Numbers match the live service (`live_check.py`)

**How:**
1. The script starts this repository's API inside its own process, with the live service's settings read from `render.yaml`.
2. It sends the same requests to that API and to the live one (125, covering every model), and compares every answer:
   * every anomaly example and February's whole payroll run;
   * 8 single chat turns, with and without a sign-in;
   * all 430 risk scores (lists by band and department, plus single look-ups for the rest);
   * every job's example resumes, a pay band for each of the 47 roles, every forecast and the monitor.
3. Numbers count as the same within one part in a million, because Windows and Linux can differ in a float's last digit. The time of the run and session ids are left out.
4. It also checks the live answers against two committed reports:
   * the 430 risk scores, bands and reasons against `cx14_attrition_risk_2026.csv`;
   * every forecast row against `cx16_forecast_2026-10_to_2027-03.csv`.

**Rehearsed:** against a local copy of the service started with `render.yaml`'s settings, every answer was the same, and the 430 risk rows and the 84 forecast rows equal the reports. A first rehearsal, with the copy's log level set differently, reported exactly that one difference in `/v1/health`, so the check does catch a difference.

**Live (20 Nov 2026):** after PR #26 was merged, Render deployed 1.0.0 (commit `e2d0d0a`). The result, in [`cx20_live_check.txt`](cx20_live_check.txt):

| Requests | Answers the same |
|---|---|
| health | 1 of 1 |
| anomaly | 6 of 6 |
| chat | 8 of 8 |
| attrition | 36 of 36 |
| resumes | 11 of 11 |
| pay band | 48 of 48 |
| forecast | 14 of 14 |
| monitoring | 1 of 1 |
| **All** | **125 of 125**, in 64 s |

* **The risk list:** all 430 people are live, and for every one of them the score (to 3 decimals), the band and the 3 reasons equal `cx14_attrition_risk_2026.csv`.
* **The forecast:** all 84 live rows equal the report's value and 80% range.
* **Two computers, one answer:** the live service runs Python 3.13.18 and my laptop 3.13.16; every number still agreed.
* **Live smoke test:** 13 of 13 in 7.7 s, memory 212 MB ([output](cx20_smoke_live.txt)).

## 5. What the audit found

1. **The registry did not say what runs.**
   * `models_info.json` called `attrition-v2` a "challenger, not shipped" and `attrition-v1` "in use". That was CX-13's decision.
   * But CX-14 explained v2, and since CX-17 the API's risk list, the chat and the monitor all use v2. v1 has never been served.
   * The registry, `attrition.VERSIONS` and the test now say "in use" for v2 and "baseline" for v1. The model files are unchanged.
2. **attrition-v2 scores women and people aged 35-44 lower** ([table](cx20_attrition_fairness.md), notebook 20). Gender and age come from the vault, used only to measure.

   | 2026 batch (430) | Average score | Raw gap | Like for like (same department and job level) | p |
   |---|---|---|---|---|
   | Women vs men | 10.8% vs 12.0% | −1.1 points | **−1.8 points** | **0.02** |
   | Aged 35-44 vs 25-34 | 9.7% vs 12.0% | −2.2 points | **−2.0 points** | **0.03** |
   | Under 25 vs 25-34 | 14.0% vs 12.0% | +2.0 points | +2.1 points | 0.22 |

   * On the training rows (out of fold), women really left more often than men (15.5% vs 13.9%), and people aged 35-44 more often than 25-34 (15.4% vs 14.4%). v2 under-states both groups and over-states men and under-25s.
   * Ranking quality is the same for every group large enough to measure (ROC-AUC 0.72 to 0.74). **Equal accuracy, unequal scores.**
   * **attrition-v1 shows no gender gap** like for like (−0.1 points, p = 0.89). Its age pattern is similar, and it leans heavily on overall experience, the input that tracks age most (Spearman 0.73).
   * With 430 people and several groups compared, p ≈ 0.02 is a warning to investigate, not proof.
   * The gap is documented in the cards and the release notes, not fixed. The Final Challenge (section 8) starts on the age side.
3. **Three chat example files** showed old wording (section 3).

## 6. Release notes and v1.0.0
* **[`RELEASE_NOTES.md`](../RELEASE_NOTES.md)** lists:
  * the 8 models with their versions, endpoints and status;
  * everything around them (API, monitor, console, checks);
  * what is **not** included: real data, real sign-in, protected data, automatic decisions, a database, retraining, always-on hosting, tests on GitHub, attrition-v3;
  * the known limits of each model and of the service;
  * the changes since 0.19.0 and how to check the release.
* **Version:** `cortexhr.__version__` and the API say **1.0.0**, and `/v1/health` has shown it since the deploy on 20 Nov (commit `e2d0d0a`).
* **Tags:** `v1.0.0` goes on `main` after the live check, so the tag holds the live evidence too. `phase-4` goes on the same commit.

## 7. Which model would I not release, if I were the manager?

**The attrition risk model (`attrition-v2`), for named employees.** Four reasons:
1. **It scores named people,** and a score next to a name can hurt someone even with a human-review note.
2. **It learned mostly from generated history:** 2,000 of 2,383 training rows. On the 383 real rows it reaches only about 0.68 ROC-AUC.
3. **It carries a drift alert:** raise timing, acknowledged until 31 Mar 2027.
4. **It scores women and people aged 35-44 lower than their real leave rates suggest** (section 5).

**What I would do instead:** use it for department totals ("Customer Support has 14 of its 58 people in the High band") until it has been checked against the real 2026 leavers in September 2027 and its gaps have been reduced.

In this training release it stays live, because CX-14, CX-17 and CX-19 required it. It runs on fictional data, for HR and Admin only, with a human-review note on every row.

## 8. Final Challenge
**Attrition-v3 without the age stand-in** is built on its own branch after this release, with its own notes on what I decided and why. It is not part of v1.0.0 and not served.

## 9. Final submission checklist (kit)

| Item | Status |
|---|---|
| Live URL works from a phone and for someone else | ✅ API from a phone (CX-17); console from a phone and by a stranger (CX-19) |
| GitHub repository clean, with a clear README and setup steps | ✅ README with setup, run, deploy and verify steps; one branch and PR per task |
| All Core outcomes met; Level-ups listed | ✅ CX-01 to CX-20 in the README's progress table |
| Official checks / answer-key comparisons attached | ✅ the vault comparisons of CX-01, 05, 06, 12 and 15, re-run in section 3 |
| Architecture diagram and release notes | ✅ sections 2 and 6 |
| 5-minute demo video | after the release |
| No secrets in the repository or history | ✅ a test scans every tracked file; gender lives only in a GitHub secret |
| Fictional-data notice present | ✅ README, release notes and every model card |

## 10. Limits of this audit
* **Where the re-run ran:** in my working environment, on the same library versions as the laptop. `evaluate_all.py` runs on the laptop too, given the vault folder; there the charts would redraw in the laptop's fonts.
* **What it compares:** that the code still produces the committed evidence. It does not say the evidence is right. The cards' limits say where each model is weak.
* **The fairness numbers rest on one batch** of 430 people and the training rows. The 45+ group is too small to read (4 people in 2026, 28 in training).
* **Not continuous:** the attrition gaps are not monitored. The monitor checks the screener and pay.

## 11. Tests (`tests/test_handover.py` and `tests/test_fairness.py`)
* **Model cards:** every model version the API serves and every registry entry has exactly one card, with the 9 parts in order, an owner and a date. The index lists every card and the model not to release.
* **The registry:** v2 is "in use", because it is the model behind the risk list; v1 is "baseline".
* **Release:** version 1.0.0; the release notes have the three required sections and every model version; CHANGELOG has 1.0.0; the architecture picture exists and the README shows it.
* **`evaluate_all.py`:** line endings, timing columns and run times are ignored, while a moved number is caught. Every kind of result (same, changed, new, filled-in) is classified on hand-made files. The evidence file covers every notebook with 0 changed.
* **`live_check.py`:** a tolerance for floats, but not for a changed band, list length or true-vs-1. It uses the live settings from `render.yaml`, and it leaves out of `/v1/health` only what changes per run.
* **`fairness.py`:** attrition records are taken before hire records, ages are moved to a date, and age bands have the right edges. `risk_gaps()` finds a gap that the raw average hides (women in a riskier department).

## 12. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What is a model card? | One page per model: what it is for and must never be used for, its data, method, metrics against a baseline, an example, fairness, limits and owner. It is how a model outlives its builder. |
| Why re-run everything at the end? | Code changes over 20 days. Re-running every notebook and comparing what it writes proves the reports still describe the code. It found three things. |
| How do you know the live numbers are the repository's? | `live_check.py` sends the same 125 requests to both and compares every answer, number by number. |
| Equal accuracy is not equal treatment: an example? | attrition-v2 ranks women as well as men (ROC-AUC 0.72 for both), yet gives them lower scores although they left more often. |
| Which model would you not release? | Attrition risk for named people: mostly generated training data, about 0.68 on real rows, a drift alert, and lower scores for women and people aged 35-44. Department totals only. |
