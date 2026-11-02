# CX-11 · Rank Resumes Against Job Descriptions

| | |
|---|---|
| **Task** | CX-11, Week 3 Day 11 · Phase 3 Advanced depth: resume screener |
| **Code** | [`cortexhr/resumes.py`](../cortexhr/resumes.py): masking, skill and years extraction, `ResumeRanker` (score, rank, explain), evaluation against the human labels |
| **Notebook** | [`notebooks/11_resume_ranking.ipynb`](../notebooks/11_resume_ranking.ipynb) (about 15 seconds; no vault needed) |
| **Tests** | [`tests/test_resumes.py`](../tests/test_resumes.py): 14 tests; whole suite **327 passed** |
| **Evidence** | [`cx11_ranking_quality.md`](cx11_ranking_quality.md) (ranking quality table) · [`cx11_misranks.md`](cx11_misranks.md) (misranking table) · [`cx11_top5_per_job.md`](cx11_top5_per_job.md) (top 5 per job with the recruiter's reason) · [`figures/cx11_ranking_quality.png`](figures/cx11_ranking_quality.png) · [`cx11_test_results.txt`](cx11_test_results.txt) |
| **API idea** | [`docs/api_notes.md`](../docs/api_notes.md): `POST /v1/resumes/rank` |

**Result:** each of the 185 resumes gets a score out of 100 for each of the 10 jobs:
* **50 points** for the job's must-have skills found in the resume;
* **20 points** for its nice-to-have skills;
* **30 points** for how closely the resume's wording matches the job ad (TF-IDF).

The score is worked out on the resume text **after** name, email, city, employers and college tier are removed. Ranked per job, it puts **47 of the 48 possible shortlisted candidates in the top 5**. Ranking by years of experience alone gets 14.

| Checklist | Result |
|---|---|
| Ranking quality is reported against human labels | **47 / 48** top-5 hits, **NDCG@5 0.958**, **Spearman 0.767**, per job and compared with 4 simpler methods (section 4) |
| 5 misranks explained | 16 resumes sit on the wrong side of the human shortlist line; 5 are explained, each with a different cause and a fix (section 5) |
| No name, gender, age or college tier in the score | Removed from the text before scoring. **0 leaks** in 185 resumes; the 25 twin pairs get **identical scores for all 10 jobs**; scrambling the protected columns changes nothing (tested) |
| You can explain the score to a recruiter | Every candidate gets one checkable sentence: *"82/100: 5 of 5 must-have skills = 50 points; 3 nice-to-have = 12; wording match = 20. Not scored: 4.8 years, meets the 3-year minimum."* |

## 1. The data, and what makes a good match

| Sheet | Rows | What it holds |
|---|---|---|
| `job_descriptions` | 10 | title, level, minimum years, **5 must-have** and 4-5 nice-to-have skills, the ad text |
| `resumes` | 185 | `resume_text` plus structured columns (name, city, college tier, skills, years, layout). 25 of them are **twins** of other resumes |
| `resume_job_labels` | 555 | each resume judged by a human for 3 jobs: a 1-5 suitability score, **shortlisted = 4 or 5** (95 of 555), the reviewer's skill coverage |
| `resume_bias_pairs` | 25 | twin pairs that differ only in name, email and college tier |

I read 3 job ads (J04 ML Engineer, J08 Accountant, J09 Account Executive) and 5 resumes (RES-0001, RES-0103 in a table layout, RES-0012 with no skills section, RES-0107 in two columns, RES-0129) before writing any code.

**What makes a good match:**
1. **the job's must-have skills**, the strongest signal;
2. **nice-to-have skills**, a little on top;
3. **experience in the same kind of work**: job titles and bullets that use the ad's words;
4. **enough years for the job's minimum**, where more is not automatically better;
5. **a relevant degree subject** (Commerce for an Accountant), never the college's tier.

**Never a match signal:** name, gender, email, city, employer, college tier, age, layout.

**What reading the resumes showed:**
* **The personal details are inside the text:** the name and a *"City | email"* line at the top, *"Tier 3 institution"* under Education, and the employer in every experience line. Removing the structured columns is not enough.
* **4 hard layouts:** two-column (lines from both columns interleaved), tables (`|`), all-caps, and **missing sections**.
* **Noisy summaries:** an accountant whose summary lists *"Ticketing Tools"*, an engineer with *"Tally"*.

## 2. Mask first, then extract (`mask_personal`, `extract_skills`, `years_of_experience`)

**Masking** works on the text alone, as a real resume has no tidy columns:
* **Name and city:** the line with the email is found first; the name is the line above it and the city is the text before `|`. Both are then removed everywhere in the text.
* **Email**, and *"Tier 1/2/3 institution"*.
* **Every employer:** *"ML Engineer, Quantum Leaf Technologies (2.2 yrs)"* becomes *"ML Engineer, (2.2 yrs)"*. The job title and duration stay.

| Masking check | Result |
|---|---|
| name / city / employer / tier words left in the masked text | **0** in 185 resumes |
| twin pairs identical after masking | **25 of 25** |

**Skills** are matched against the 80 skills named in the 10 job ads:
* **Whole words, singular or plural:** *REST API* = *REST APIs*.
* ***MS Excel* = *Excel***; *data visualisation* = *Data Visualization*.
* **Longest first, and a match uses up its words**, so *"Google Analytics"* is not also *"Analytics"*.

Masking employers first also fixed an extraction bug: employer names such as *"Harbor Analytics"* gave 33 resumes the *Analytics* skill.

| Extraction check (against the resumes' `skills` column, used only for checking) | Result |
|---|---|
| precision | **0.964**. The extras are real evidence the column does not list: *GST* in *"Prepared GST returns"*, *Power BI* from a certification, *Statistics* from *"M.Sc Statistics"* |
| recall | **0.974**. All 33 misses are in *Missing sections* resumes, whose text never names those skills |
| years of experience (from *"N years of experience"*, else the sum of the role durations) | **185 of 185** right |

## 3. The score

| Part | Points | How |
|---|---|---|
| must-have skills | **50** | share of the job's 5 must-haves found (10 each) |
| nice-to-have skills | **20** | share of the nice-to-haves found |
| wording match | **30** | TF-IDF cosine between the **masked** resume and the ad (English stop words removed), scaled so the closest pair = 1 |
| years of experience | **0** | shown as *"meets the N-year minimum"* or *"below"*, **not scored** (section 6) |

* **The weights were fixed before I looked at the labels.**
* **Why TF-IDF:** it weights words that are common in one text but rare across all of them. A job's skills and title count more than *"team"* or *"delivery"*.
* **Why skills as well as TF-IDF:** skill overlap is exact and easy to explain. TF-IDF adds the experience bullets and titles that the skill list misses, and it breaks ties.

**A score card** (RES-0001 for J04 ML Engineer):

| must-have | nice-to-have | wording | total | not scored |
|---|---|---|---|---|
| 5 of 5 = **50** (Python, Machine Learning, scikit-learn, SQL, Model Deployment) | 3 of 5 = **12** (TensorFlow, PyTorch, MLOps) | cosine 0.296 / 0.445 → **19.9** | **81.9** | 4.8 years, meets the 3-year minimum |

## 4. Ranking quality against the human labels (evidence: [ranking quality table](cx11_ranking_quality.md))

For each job, I rank the 47-64 resumes a human judged for it, and compare:
* **top-5 hits:** how many of my top 5 the human shortlisted. The most possible is 48, because J02 has only 3 shortlisted.
* **NDCG@5:** 1.0 = my top 5 are the human's best, in the best order (graded on the 1-5 score).
* **Spearman:** agreement of my whole order with the human scores.

| Method | Top-5 hits (of 48) | NDCG@5 | Spearman |
|---|---|---|---|
| random order | 4 | 0.161 | -0.036 |
| years of experience only | 14 | 0.307 | 0.334 |
| wording match only (TF-IDF, masked) | 45 | 0.904 | 0.709 |
| must-have skills only (ties broken by wording) | 47 | 0.936 | 0.754 |
| **FINAL: skills 50 + 20, wording 30** | **47** | **0.958** | **0.767** |

![Ranking quality](figures/cx11_ranking_quality.png)

| Job | Labelled | Shortlisted | Top-5 hits | NDCG@5 | Spearman |
|---|---|---|---|---|---|
| J01 Software Engineer | 64 | 7 | 5 / 5 | 1.000 | 0.769 |
| J02 Senior Software Engineer | 47 | 3 | **2 / 3** | 0.885 | 0.768 |
| J03 Data Analyst | 60 | 12 | 5 / 5 | 1.000 | 0.792 |
| J04 ML Engineer | 62 | 16 | 5 / 5 | 0.819 | 0.913 |
| J05 Product Manager | 57 | 9 | 5 / 5 | 1.000 | 0.770 |
| J06 Customer Support Executive | 49 | 6 | 5 / 5 | 1.000 | **0.481** |
| J07 HR Executive | 49 | 8 | 5 / 5 | 1.000 | 0.785 |
| J08 Accountant | 55 | 9 | 5 / 5 | 1.000 | 0.791 |
| J09 Account Executive | 57 | 14 | 5 / 5 | 0.886 | 0.816 |
| J10 Digital Marketing Executive | 55 | 11 | 5 / 5 | 0.991 | 0.786 |

**Reading the results:**
* **Skills do most of the work; wording breaks ties.**
  * The must-have points have only 6 values (0, 10, …, 50), so many candidates tie. With ties broken by resume id instead of wording, must-haves alone get 45.
  * Adding nice-to-haves and wording lifts NDCG@5 from 0.936 to 0.958.
* **J04 has 5 / 5 hits but NDCG 0.819**: all 5 are shortlisted, but only 2 of the 4 candidates the human rated 5 are among them.
* **J06 Customer Support has the weakest order (Spearman 0.48):** its skills are soft (*Empathy*, *Problem Solving*) and many applicants list them.
* **Were the weights lucky?** I checked other weights after the fact: 8 settings give 45-48 hits and NDCG 0.87-0.965 (table in the evidence file). The result does not hang on 50/20/30, and I kept the weights fixed rather than pick the best row, which would be tuning on the answers.
* **Ranking all 185 resumes per job**, not just the labelled ones: only 2 unlabelled resumes reach any top 5. They are the twins RES-0123 and RES-0161 at places 4-5 for J02, with the same score (60.7), as they should have. They applied for Software Engineer and have 4 of the 5 Senior must-haves. Nobody labelled them for J02, so this is not a known error.

## 5. Misranks (evidence: [misranking table](cx11_misranks.md))

For each job the human shortlisted *k* people. A **misrank** is a shortlisted person I put below place *k*, or a non-shortlisted person I put inside the top *k*. **16 of 555** labels are misranked: 8 strong candidates ranked too low and 8 weaker ones ranked too high. Five explained, each with a different cause:

| # | Resume · job | Human | Our place (shortlist size) | What went wrong | Fix |
|---|---|---|---|---|---|
| 1 | **RES-0012 · J09** Account Executive | **5** | 19 (14) | **Skills in other words.** No SKILLS section; the text says *"Generated 26 qualified leads every month"*, not *"Lead Generation"*. The text names 2 of 5 must-haves; the reviewer, who had the full skills list, credits 4 | Flag *"few skills found, read by hand"*; map experience bullets to skills (leads → Lead Generation) |
| 2 | **RES-0090 · J02** Senior SWE | 4 | 6 (3) | **Missing section.** Only Docker is named in the text; Python and REST APIs are in the skills list the reviewer saw. 7.9 years of experience score 28/100. **The only shortlisted person missing from a top 5** | Same as 1 |
| 3 | **RES-0129 · J02** Senior SWE | 3 | 3 (3) | **Nice-to-haves made up for must-haves.** 3 of 5 must-haves (no System Design, no REST APIs), but 4 nice-to-haves add 16 points. The human calls missing must-haves a *"Partial match"* | Count nice-to-haves only when at least 4 of 5 must-haves are there |
| 4 | **RES-0107 · J10** Digital Marketing | 3 | 11 (11) | **Too little experience.** 0.7 years against a 2-year minimum; years are not scored. We also found 4 of 5 must-haves where the reviewer counted 3 (*Email Campaigns* is only in the bullet *"Ran email campaigns"*). The human shortlisted RES-0027 with 1.4 years for the same job, so the minimum is not a strict rule for them | Keep years out of the points and show *"below the minimum"* beside the score (done) |
| 5 | **RES-0182 · J03** Data Analyst | 4 | 13 (12) | **A dead heat.** 54.6 vs 54.7 for RES-0101 (human 3). Both have 4 of 5 must-haves and Power BI; RES-0101's Power BI comes from a certification the reviewer did not count | Show scores in bands, not a hard cut-off; small gaps are not meaningful |

**Patterns:**
* **Missing-sections resumes are the biggest risk.** They cause 3 of the 8 *"ranked too low"* (RES-0012, RES-0090, RES-0130), because a text reader can only score what the text says.
* **None of the 16 is caused by a protected detail:** their scores do not change with any name, city, employer or tier.

## 6. Think for yourself: would I rank on years of experience alone? Who would that disadvantage?

**No.**

**It ranks badly:**
* 14 of 48 top-5 hits, against 47 for skills plus wording.
* For J04 ML Engineer, its top 5 includes 3 Product Manager applicants with 7-9 years (human scores 1-2). Years say how long, not at what.

**Who it would disadvantage:**
* **People with career breaks**, more often women after maternity or caring for family, and anyone who was ill.
* **Younger people and recent graduates.** Years track age, so ranking on years is close to ranking on age, which many countries' hiring laws forbid.
* **Career changers**, whose years are in another field.
* **People with informal, part-time or freelance experience** that is not counted as *"years"*.

**The human labels lean the same way:**

| Years (own job family) | Applicants | Mean human score | Shortlisted |
|---|---|---|---|
| 0-1 | 28 | 2.21 | **0%** |
| 1-2 | 32 | 3.12 | 28% |
| 2-4 | 62 | 3.60 | 56% |
| 4-6 | 38 | 3.89 | 82% |
| 6-10 | 25 | 4.16 | 80% |

* Nobody with a year or less was shortlisted, and years track the human score (Spearman 0.59).
* A model trained to copy these labels would learn this bias. That is why years are shown as *"meets the minimum: yes / no"* and earn **no points**.
* A 10-point bonus for meeting the minimum would agree more with the humans (Spearman 0.77 → 0.80, 48 hits). But whether a minimum is a hard filter is a recruiter's decision, made openly, not one hidden inside a score.

## 7. Features used and never used

| Used in the score | Shown, not scored | Never used (masked or never read) |
|---|---|---|
| must-have skills found in the text | years of experience, and whether they meet the minimum | candidate name, email, city |
| nice-to-have skills found in the text | | employer names |
| TF-IDF wording match of the **masked** text against the job ad | | college tier |
| | | gender, age, photo (not in the data, and refused by the API idea) |
| | | the human labels and the reviewer's skill coverage (used only to measure) |
| | | the structured columns `skills`, `total_experience_years` (used only to check the extractor) |

## 8. A ranking endpoint (idea, in [`docs/api_notes.md`](../docs/api_notes.md))

* **Endpoint:** `POST /v1/resumes/rank`.
* **Input:** a job (`job_id`, or the skills, minimum years and ad text) and 1 to 500 resumes as **plain text**.
* **Output, per resume:** rank, score and its three parts, skills found and missing, years and whether they meet the minimum, the one-line explanation, and `model_version`.
* **Protection:** the request schema forbids `gender`, `age`, `college_tier`, `name` and similar fields (422), and the server masks the text itself before scoring.
* **When it gets built:** with the unified API in CX-17.

## 9. Tests (evidence: [`cx11_test_results.txt`](cx11_test_results.txt))

| Tests | What they prove |
|---|---|
| `test_masking_removes_name_email_city_employers_and_tier` | 0 leaks in all 185 resumes |
| `test_twins_get_identical_scores_for_every_job` | 25 pairs × 10 jobs, identical score dicts |
| `test_changing_protected_details_does_not_change_the_score`, `test_ranking_never_reads_the_protected_columns` | a new name, city, employer and tier change nothing; scrambled columns give the same ranking |
| `test_skill_extraction_agrees_with_the_skills_list`, `test_longer_skills_win_and_aliases_count`, `test_years_of_experience`, `test_hard_layouts_are_read` | extraction precision ≥ 0.93 and recall ≥ 0.95; *Google Analytics* is not *Analytics*; years 185/185; caps and table layouts read like clean ones |
| `test_score_adds_up_and_stays_in_range`, `test_years_are_shown_but_never_scored`, `test_explanation_is_checkable` | the recruiter's arithmetic holds; 1 vs 9 years give the same score |
| `test_ndcg`, `test_ranking_quality_tripwire`, `test_experience_alone_ranks_far_worse` | quality stays ≥ 45 hits / NDCG 0.90 / Spearman 0.70; years alone ≤ 20 hits |

* **Whole suite: 327 passed** (pandas 3.0 / scikit-learn 1.9).
* **On pandas 2.2 / scikit-learn 1.7:** 325 passed and 2 skipped (by design). The notebook's evidence files are identical there.

## 10. Honest limits

* **A text reader only sees what the text says.** Resumes that describe skills instead of naming them (*"generated qualified leads"*) are under-ranked. The API idea flags them for a person to read.
* **The skill list is the job ads' 80 skills.** A new job with new skills extends it automatically, but synonyms (*"ML"* for *Machine Learning*) need adding by hand.
* **TF-IDF was fitted on all 185 resumes and the 10 ads** (no labels involved). A new batch of resumes uses the same vocabulary, and the wording points are scaled to the closest pair seen when fitting.
* **The labels come from one review and lean on years.** Agreeing with them is not the same as being fair; that is CX-12's job (twin gaps and group gaps, with the protected attributes from the vault).
* **A twin test only catches what the twins differ in** (name, email, tier). It cannot show bias carried by job titles, gaps in dates or the way people write, which is also for CX-12.
* **A shortlist aid, not a decision.** Small gaps (0.1 points in misrank 5) are not meaningful, and a person reviews every candidate.

## 11. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| How is the score made? | 10 points per must-have skill found (50), up to 20 for nice-to-haves, up to 30 for how closely the wording matches the ad. A recruiter can add it up. |
| What is TF-IDF? | It turns a text into word weights: high for words frequent in this text but rare overall. The cosine between the resume's and the ad's weights says how alike they are. |
| How do you know the name does not matter? | It is removed from the text before scoring. The 25 twin pairs, which differ only in name, email and tier, get identical scores for every job, and a test changes the protected details and checks the score. |
| Why not use years of experience? | Alone it gets 14 of 48 hits against 47, and it favours older people and penalises career breaks. It is shown to the recruiter, not scored. |
| What is NDCG@5? | A score for the top 5: 1.0 when they are the human's best, in the best order. Mistakes near the top cost more. |
| Your worst misrank? | RES-0012, rated 5 by the human, ranked 19th: it has no skills section and describes lead generation without naming it. |
