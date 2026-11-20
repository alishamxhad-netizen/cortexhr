# CX-20 Final Challenge · attrition-v3 without the age stand-in

| | |
|---|---|
| **Branch** | `cx-20-final-challenge`: built on its own branch after release v1.0.0, and kept as a proposal (not merged into the release) |
| **Notebook** | [`notebooks/21_final_challenge_attrition_v3.ipynb`](../notebooks/21_final_challenge_attrition_v3.ipynb) (about 2 minutes; steps 4-6 need the vault, used only to measure) |
| **Evidence** | [`reports/cx20_challenge_attrition_v3.md`](../reports/cx20_challenge_attrition_v3.md) · [chart](../reports/figures/cx20_challenge_v2_v3.png) |
| **Model** | `models/attrition_v3.joblib`, registered as a **challenger, not served** · [model card](model_cards/attrition-v3.md) |
| **Code** | `cortexhr/features.py` (`exclude=` for inputs a version leaves out) · `cortexhr/attrition.py` (`attrition-v3`, `V3_EXCLUDED`) · [`tests/test_challenge.py`](../tests/test_challenge.py) |
| **Result** | Same accuracy, but no smaller gaps. **By the rule I fixed before running it, I do not recommend v3 as a fairness fix,** and the live list stays on v2 |

## 1. Why this improvement
* **The audit's finding:** CX-20's audit found that `attrition-v2`, the model behind the live risk list, scores **women 1.8 points** and **people aged 35-44 2.0 points** below comparable colleagues (same department and job level; p = 0.02 and 0.03). Yet their real leave rates are not lower.
* **The obvious suspect:** of the model's inputs, **overall experience** tracks age most (Spearman 0.73). CX-14 had already shown it adds no accuracy and recommended dropping it from the next version.
* **Why this model:** the attrition risk list is the most sensitive thing CortexHR produces, because it scores named people. "A better fairness fix" was the task's own example of a challenge.

## 2. What I decided before running anything

| Option | Decision | Why |
|---|---|---|
| **Drop overall experience** (`total_experience_years`) | **chosen** | The input most linked to age, which the person cannot change and which adds no accuracy. Removing one input is a clean test: any change can be blamed on it |
| Drop every input linked to age: job level (0.61), tenure (0.36), raises received (0.34) | no | They describe the job or are real retention signals: new joiners do leave more. Without job level, "like for like" cannot be measured either |
| Neutralise experience, as the pay model does with the career gap (fit it, then set it to 0) | not now | That works for a linear model. A tree model has no single term to set to zero |
| Re-weight or re-calibrate the scores per gender or age group | no | It needs gender and age when training or scoring, which puts protected data inside the model. The project's rule is that protected data is used only to measure |
| Re-tune v3's settings | no | Two changes at once: a difference could no longer be blamed on the input |

**The decision rule, written before the run.** v3 is recommended over v2 only if both hold:
* **(a) Accuracy holds:** on the same folds, the paired test does not find v3's ROC-AUC lower (p < 0.05).
* **(b) Fairness is not worse:** no group of 50 or more people moves further from its real leave rate than under v2.

**Either way, v3 is not switched on live.** My release judgement is that neither version should score named people yet; a manager decides.

## 3. What happened

**Accuracy (rule a: holds).**

| | ROC-AUC (5 folds) | PR-AUC | Leavers in the top 10% | Brier |
|---|---|---|---|---|
| attrition-v2 | 0.7246 ± 0.0267 | 0.349 | 94 | 0.1124 |
| attrition-v3 | 0.7250 ± 0.0284 | 0.349 | 92 | 0.1124 |

* **On the CX-03 folds:** v3 minus v2 is +0.0004 (3 of 5 folds won, p = 0.90).
* **On 25 fresh folds:** −0.0001 (p = 0.96).
* **No difference.**

**The 2026 batch:**
* 95.8% of people keep their band, and 39 of the 43 High stay High. The largest score change is 2.4 points.
* EMP-0599 is still first, at 0.454, with the same 3 reasons.
* Reasons that mention career stage: from 49 people's top 3 to none. The first reason changed for 27 people.

**Fairness (rule b: fails).**
* **Gender:** the gap like for like moved from −1.8 to −1.7 points.
* **Age:** the 35-44 gap moved from −2.0 to −2.2 (p = 0.02), and the under-25s from +2.1 to +1.9.
* **Out of fold:** every group of 50+ ended 0.0 to 0.2 points further from its real leave rate:

  | Group | v2: scored minus real leave rate | v3 |
  |---|---|---|
  | Men | +1.5 points | +1.6 points |
  | Aged 25-34 | +1.0 | +1.1 |
  | Aged 35-44 | −0.5 | −0.6 |
  | Under 25 | +1.6 | +1.8 |

  These moves are tenths of a point, within noise, but the rule asked for "not worse", and they are not better.

**Where v2's gaps come from.** SHAP splits every score into drivers; this is each driver's average contribution in one group minus another, in log-odds.

| Gap | Drivers that push it |
|---|---|
| **Aged 35-44 vs 25-34** | **time in the company or position −0.117**: longer tenure lowers their scores · engagement −0.045 · bonus −0.032 · *experience +0.022, the other way* |
| **Women vs men** | **engagement −0.096**: women report higher engagement, which lowers their scores · time in position −0.029 · attendance and leave −0.017 · manager changes −0.014 |

So the age gap comes mainly from tenure, and experience had been pushing slightly *against* it. That is why removing experience widened the age gap a little instead of closing it.

## 4. The decision
**By the rule I fixed before the run: keep `attrition-v2`. `attrition-v3` is not recommended as a fairness fix.** It costs no accuracy, but it does not reduce either gap, and it widens the age gap by a few tenths of a point. v3 stays registered as a challenger, documented and not served.

**One question I would hand to the manager rather than decide in code:** should experience be dropped anyway? It adds nothing to accuracy, and 49 people's explanations mention career stage. That is a policy choice about which reasons HR is comfortable seeing, not a fairness fix.

## 5. What it does not fix, and what I would do next
* **Why removing an input did not help:** the gaps come from **real signals whose link to leaving differs by group.**
  * Women report higher engagement, so the model gives them lower scores, yet they left more often (15.5% against 13.9%).
  * Longer-serving staff get lower scores, yet the 35-44 group left more often than 25-34 (15.4% against 14.4%).
  * Removing a proxy cannot fix a relationship like that.
* **What I would do next:**
  1. **Measure on real outcomes:** check both versions against the real 2026 leavers in September 2027, including the group gaps.
  2. **Ask why:** with HR, find out why women with high engagement still leave, for example from exit interviews. The survey may be missing what matters (workload, flexibility, career moves), and that would be the input to add.
  3. **Keep the list at department level** until then: the release decision stands.
  4. **Monitor the gaps:** add them to the monitor so that every run reports them, as it already does for pay.
* **What I learned:** *removing a proxy is not a fairness fix by itself. Measure the gap before and after, and find where it comes from. The first idea can be wrong, and a rule written in advance stops me from talking myself into it.*

## 6. How to check it
* **`python -m pytest tests/test_challenge.py`** (4 tests):
  * v3 leaves out only experience;
  * adding 20 years of experience moves no v3 score (it does move v2's);
  * v3 is a registered challenger and the API still serves v2;
  * the evidence and these notes exist.
* **Re-run** `notebooks/21_final_challenge_attrition_v3.ipynb` (about 2 minutes, with the vault folder in or next to the repository).
