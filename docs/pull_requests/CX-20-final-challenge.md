## Ticket
CX-20 · Final Challenge: one improvement, on its own branch, without a guide. **attrition-v3 without the age stand-in.**

## What I changed
- **`attrition-v3`:** attrition-v2 without `total_experience_years`, the input that tracks age most (Spearman 0.73), using v2's settings and not re-tuned.
  - Saved as `models/attrition_v3.joblib`.
  - Registered as a **challenger, not served**.
  - Model card: `docs/model_cards/attrition-v3.md`.
- **`cortexhr/features.py`:** `build_pipeline(exclude=...)`, for inputs a model version leaves out.
- **`cortexhr/attrition.py`:** `attrition-v3` and `V3_EXCLUDED`.
- **`notebooks/21_final_challenge_attrition_v3.ipynb`:** compares v2 and v3 on the same folds, the 2026 batch, the gender and age gaps, and where the gaps come from. The decision rule was fixed before the run.
- **`docs/final_challenge.md`:** what I decided and why, what happened, and what it does not fix.
- **Tests:** `tests/test_challenge.py` (4); the attrition load test covers v3; the model-card test knows the challenger.
- **CHANGELOG:** an *Unreleased* entry.
- **Evidence:** `reports/cx20_evaluation_rerun.md` now covers notebook 21 too.

## How I tested it
- `python -m pytest` → **all tests pass**, including:
  - adding 20 years of experience moves no v3 score (it moves v2's);
  - the API still serves v2.
- `python evaluate_all.py --vault <vault>`: all 18 notebooks run again, and every table and number is the same, including notebook 21's.

## Results
| | attrition-v2 | attrition-v3 |
|---|---|---|
| ROC-AUC (same 5 folds) | 0.7246 | 0.7250 (+0.0004, p = 0.90) |
| Women vs men, like for like | −1.8 points | −1.7 points |
| Aged 35-44 vs 25-34, like for like | −2.0 points | −2.2 points |

**Decision, by the rule fixed in advance:** keep v2; v3 is not recommended as a fairness fix. The gaps come from tenure and engagement, not from experience.

## Notes for the reviewer
- **Please keep this PR open** as the record of the challenge. Merging it would change nothing that is served: the API keeps v2.
- **For HR to decide:** whether to drop experience anyway. It adds no accuracy, and 49 people's reasons mention career stage. That is a policy choice, not a fairness fix.

## Checklist
- [x] Tests pass  - [x] No secrets committed  - [x] I can explain every line
- [x] Built on its own branch, without a guide
- [x] What I decided and why: `docs/final_challenge.md`
