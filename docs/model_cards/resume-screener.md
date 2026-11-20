# Model Card: Resume screener · `resume-rank-1.1` (CX-20)

| | |
|---|---|
| **Status** | **In use.** It serves `POST /v1/resumes/rank` (HR and Admin, 1 to 50 resumes a call), `GET /v1/resumes/jobs`, the console's *Resume screener* tab and the monitor's twin-resume check |
| **Built in** | CX-11 (screener, `resume-rank-1.0`), CX-12 (fairness audit and fixes → `1.1`), CX-17 (API), CX-18 (monitored) |
| **Evidence** | [CX-11 report](../../reports/CX-11_resume_ranking_report.md) · [ranking quality](../../reports/cx11_ranking_quality.md) · [CX-12 report](../../reports/CX-12_fairness_audit_report.md) · [before / after gaps](../../reports/cx12_before_after.md) · [group gaps](../../reports/cx12_group_gaps.md) · [fairness statement](../../reports/cx12_fairness_statement.md) |

## Purpose
Rank resumes for one of the 10 job ads with a score out of 100 that a recruiter can check line by line, so that the recruiter reads the most relevant resumes first.

## Not for
* **Rejecting anyone automatically.** A recruiter reads every resume; the score only orders the pile.
* **Jobs outside the 10 ads.** The score needs a job's must-have and nice-to-have skills.
* **Judging experience, potential or culture fit.** Years are shown, never scored.

## Data
* `job_descriptions`: 10 ads. Each has a title, a level, a minimum number of years, 5 must-have and 4-5 nice-to-have skills, and the ad text.
* `resumes`: 185 resumes. 25 of them are **twins** of others, differing only in name and email, or in name, email and college tier.
* `resume_job_labels`: 555 human judgements (each resume for 3 jobs, scored 1-5; shortlisted = 4 or 5, 95 of 555). **Used only to measure**, never to fit.
* `unlock_CX-12` (vault): gender and college tier, opened **after** the twin gaps had been frozen, and used only to measure group gaps.
* **Removed before scoring:**
  * name, email, city, employers and college tier;
  * personal-details lines (date of birth, marital status and the like);
  * the "Location" line of the ads.

## Method
* **Mask** the personal details above.
* **Find skills:** the 80 skills named in the 10 ads, longest match first, with known spellings and singular or plural forms.
* **Score out of 100:**
  * **50 points** for the share of the job's 5 must-have skills found;
  * **20 points** for its nice-to-have skills;
  * **30 points** for how closely the masked resume's wording matches the ad. This uses TF-IDF restricted to the ads' own 167 words, so words that only appear in resumes, such as a city, cannot matter.
* **Not scored:** years of experience. They are shown next to the job's minimum, never added.
* **No saved file:** at start-up the screener is fitted on the 10 ads and the 185 kit resumes. Same code and same data give the same scores.

## Metrics
Measured against the 555 human labels, ranking each job's labelled resumes.

| Method | Top-5 hits (of 48 possible) | NDCG@5 | Spearman |
|---|---|---|---|
| Random order | 4 | 0.161 | -0.036 |
| Years of experience alone | 14 | 0.307 | 0.334 |
| TF-IDF wording alone (masked) | 45 | 0.904 | 0.709 |
| Must-have skills alone | 47 | 0.936 | 0.754 |
| `resume-rank-1.0` (CX-11) | 47 | 0.958 | 0.767 |
| **`resume-rank-1.1` (CX-12, in use)** | **48** | **0.968** | **0.759** |

* **Skill extraction** against the labels' coverage: precision 0.964, recall 0.974. All 33 misses are in resumes laid out as "Missing sections".
* **Re-run on 20 Nov 2026:** every CX-11 and CX-12 table came out the same.

## Explanations
* **Every candidate gets one sentence** with the arithmetic of their score, the skills found and missing, and the years not scored.
* **Worked example** (J03 Data Analyst, the top of the 185 kit resumes): RES-0097, "87/100: 5 of 5 must-have skills = 50 points; 4 nice-to-have = 16; wording match = 21. Not scored: 3.5 years, meets the 2-year minimum."
* **On the live console (CX-19):** the six example resumes for J03 ranked from 87 down to 14 out of 100, each with its skills found and missing.

## Fairness
* **Twins:** the 25 twin pairs get **identical scores for all 10 jobs**, a gap of 0.00 in all 250 comparisons. Without masking, 20 of the 25 pairs differed, by up to 0.7 points.
* **One-detail edits:** every resume was edited in one detail at a time (city, a relocation line, college tier, employer, a gender line, a women's club, a career break). Not one score moves. These edits found 4 leaks the twins could not show, all closed in 1.1.
* **Groups (vault):**

  | Groups | Raw gap | Like for like | Shuffle p |
  |---|---|---|---|
  | Women − men | +2.69 (59.3 vs 56.7) | −1.05 | 0.36 |
  | Tier 1 − tier 3 | | −0.41 | 0.81 |
  | Tier 2 − tier 3 | | −1.14 | 0.47 |

  Like for like means the same job and the same number of must-have skills. The screener's shortlist rates equal the human's: women 18.5% and 18.5%, men 16.2% and 16.2%.
* **Why twins matter:** a planted 3-point penalty on every woman kept accuracy and even made group shortlist rates equal. Only the twin test caught it.
* **Monitored:** the twin check runs in every monitor run (CX-18) and is OK.

## Limits & risks
* **Proxies the tests cannot see:** degree names, ways of writing, and gaps beyond the 7 edits.
* **Thin evidence:** with 185 resumes, a like-for-like gap of about 2 points cannot be ruled out.
* **Labels lean on years:** the human scores follow years, with a Spearman of 0.59 within a job family, and none of the 28 people with 0-1 years was shortlisted. The screener ignores years, so it can rank a junior with the right skills higher than a human would.
* **Only 80 skills and English resumes:** a skill the ads do not name earns nothing.
* **Drift signs to watch:** new job ads (new skills to add), resume layouts the extractor misses, and the share of resumes with few skills found (the API warns).

## Version & owner
* **Version:** `resume-rank-1.1` (CX-12). Weights 50 / 20 / 30, wording vocabulary = the ads' words, masking on.
* **Files:** code in `cortexhr/resumes.py`. No model file: fitted at start-up from `job_descriptions` and `resumes`.
* **Earlier version:** `resume-rank-1.0`, still reproducible with `ResumeRanker(jobs, job_words_only=False)`, which notebook 11 pins (a test checks that its CX-11 numbers stay exactly the same).
* **Owner:** Shamshad Ali · card written 20 Nov 2026.
