# CX-12 · Fairness Audit of the Resume Screener

| | |
|---|---|
| **Task** | CX-12, Week 3 Day 12 · Phase 3 Advanced depth: fairness audit |
| **Code** | [`cortexhr/fairness.py`](../cortexhr/fairness.py) (twin gaps, one-detail edits, group gaps, like-for-like gap, shuffle test) · [`cortexhr/resumes.py`](../cortexhr/resumes.py) (the screener, now `resume-rank-1.1`) |
| **Notebook** | [`notebooks/12_fairness_audit.ipynb`](../notebooks/12_fairness_audit.ipynb) (about 1 minute; needs `04_Validation_Vault/` in the repo folder or next to it) |
| **Tests** | [`tests/test_fairness.py`](../tests/test_fairness.py): 20 cases, no vault needed; whole suite **347 passed** |
| **Evidence** | [`cx12_before_after.md`](cx12_before_after.md) (before and after gap table) · [`cx12_fairness_statement.md`](cx12_fairness_statement.md) (fairness statement) · [`cx12_group_gaps.md`](cx12_group_gaps.md) · [`figures/cx12_before_after.png`](figures/cx12_before_after.png) · [`cx12_twin_gaps_before_vault.csv`](cx12_twin_gaps_before_vault.csv) (frozen before the vault was opened) · [`cx12_test_results.txt`](cx12_test_results.txt) |

**Result:**
* **Twins:** the screener gives the 25 twin pairs **identical scores for all 10 jobs**. Without masking, 20 of 25 pairs differed.
* **Beyond the 25 pairs:** editing every resume in one detail found **4 more leaks** the twins could not show. CX-12 closes them.
* **Ranking quality held:** 48 of 48 top-5 hits, NDCG@5 0.968.
* **A planted 3-point penalty on every woman** kept accuracy and even made the group shortlist rates equal. Only the twin test caught it.

| Checklist | Result |
|---|---|
| Average twin gap before and after is reported | **Before** (no masking): mean \|gap\| **0.13** points, largest 0.7, 20 of 25 pairs. **After:** **0.00** in all 250 pair-job comparisons (section 2) |
| Ranking quality is still reported | 47 → **48 of 48** top-5 hits; NDCG@5 0.958 → **0.968**; Spearman 0.767 → **0.759** (section 5) |
| Statement is honest about what remains | [`cx12_fairness_statement.md`](cx12_fairness_statement.md): untested proxies, thin groups, a like-for-like gap too small to rule out with 185 resumes, labels that lean on years (section 9) |
| You can explain why equal accuracy is not equal treatment | A planted 3-point penalty on every woman: NDCG 0.954, Spearman 0.763, group shortlist rates **exactly equal**, yet all 25 women score 3 points below their male twins (section 7) |

## 1. What I tested, and the order I did it in

1. **Scored all 25 twin pairs** (`resume_bias_pairs`) for all 10 jobs with three versions of the screener, and **saved the gaps to [`cx12_twin_gaps_before_vault.csv`](cx12_twin_gaps_before_vault.csv) before opening the vault**. After opening it, the notebook checks that the gaps are unchanged (`True`).
2. **Opened `unlock_CX-12`** (`inferred_gender`, `college_tier` for all 185 resumes). It is used only to measure and never reaches the screener.
3. **Edited every resume in one detail** at a time, to test what the twins do not vary.
4. **Measured group gaps** and **ranking quality** after each change.
5. **Planted two biases** as positive controls, to show the tests can fail.

| Version | Masking (`mask_personal`) | The wording match counts |
|---|---|---|
| **before** | off (the CX-11 recipe with masking switched off) | every word |
| **CX-11** (as shipped) | name, email, city, employers, college tier | every word |
| **after (CX-12)** | the same, **plus personal-details lines** | **only words that appear in the job ads**, without the ads' *Location* line |

## 2. Before and after: the twin gap (evidence: [gap table](cx12_before_after.md))

`gap = twin score - original score` for the job the pair applied for (points out of 100).

| Version | Mean gap | Mean gap, female - male | Mean \|gap\| | Largest \|gap\| | Pairs with a gap | Top-5 hits | NDCG@5 | Spearman |
|---|---|---|---|---|---|---|---|---|
| before | +0.03 | -0.06 | **0.13** | 0.7 | **20 of 25** | 47 / 48 | 0.958 | 0.763 |
| CX-11 | 0.00 | 0.00 | **0.00** | 0.0 | 0 | 47 / 48 | 0.958 | 0.767 |
| **after (CX-12)** | **0.00** | **0.00** | **0.00** | **0.0** | **0** | **48 / 48** | **0.968** | **0.759** |

![Before and after](figures/cx12_before_after.png)

* **Across all 10 jobs (250 comparisons):** before, 21 pairs have a gap somewhere; after, none.
* **Why there was a gap before:** each name and email is a rare word, so TF-IDF gives it a big weight. A big weight on a word no job uses makes the resume look a little less like every ad. The sign follows how rare a name is, not gender (female - male averages -0.06).
* **Only one gap moved anybody:** BP-20's twins are 0.7 points apart, and for 3 other jobs 1 or 2 candidates fall between them.
* **The college tier changed nothing, even before masking, but only by accident.** The default tokenizer drops one-character words, so *"Tier 1"* and *"Tier 3"* both read as *"tier"*. Masking the tier makes that deliberate.

## 3. What the vault showed

* **Every pair swaps gender:** 14 female originals have a male twin, and 11 male originals a female twin. 111 of the 185 resumes are inferred male and 74 female.
* **The tier changes in 13 pairs:** 7 from Tier 3 to Tier 1, 4 from Tier 2 to Tier 1, 2 from Tier 1 to Tier 3. The vault's `college_tier` equals the resumes column.
* **The human labels treat twins identically:** each pair was labelled for the same 3 jobs, and all 75 twin labels match. Like for like (same job, same number of must-have skills), the human scores show no gender gap (-0.01 on the 1-5 scale).

## 4. Reducing the gap: mask or remove, rerun, measure again

**4a. The twins.** Masking (CX-11) closes the twin gap: 20 pairs → 0.

**4b. Beyond the twins.** The 25 pairs only vary name, email and tier. So I edited **all 185 resumes**, one detail at a time, and scored both versions for the job each applied for. The screener is fitted on both versions, so the new words are in its vocabulary, as they would be if real resumes contained them. Each cell gives the average change (B - A), the largest change, and how many of the 185 scores moved:

| Edit (A vs B) | before | CX-11 | **after (CX-12)** | lock 2 alone |
|---|---|---|---|---|
| city: metro vs small town | 0.00 (0 moved) | 0.00 (0) | **0.00 (0)** | 0.00 (0) |
| relocation line: *Erode* vs *Hyderabad* (a city every ad names) | +0.24 (max 0.3, 185) | **+0.28 (max 0.4, 167)** | **0.00 (0)** | 0.00 (0) |
| college: Tier 1 vs Tier 3 | 0.00 (0) | 0.00 (0) | **0.00 (0)** | 0.00 (0) |
| employer: *Small Town Traders* vs *Zenith Global Technologies* | +0.97 (max 1.2, 185) | 0.00 (0) | **0.00 (0)** | **+0.64 (max 1.3, 185)** |
| personal details: *Gender: Male* vs *Gender: Female* | -0.01 (max 0.1, 22) | **-0.01 (max 0.1, 27)** | **0.00 (0)** | 0.00 (0) |
| activity: *chess club* vs *women's chess club* | -0.03 (max 0.1, 51) | **-0.04 (max 0.1, 71)** | **0.00 (0)** | 0.00 (0) |
| career break: none vs *2021-2023: caring for family* | -0.15 (max 0.4, 171) | **-0.21 (max 0.5, 180)** | **0.00 (0)** | 0.00 (0) |

**What the CX-11 screener still let through:**
* **a career-break line:** 180 of 185 scores went down, by up to 0.5 points. Career breaks are more common for women and carers;
* **a city named in the ads** (*Location: Bengaluru, Chennai or Hyderabad*): up to 0.4 points;
* **a *Gender: Female* line, or the word *women's*:** up to 0.1 points each. For the *Gender* line, the pool was the realistic mix: 111 *Male*, 74 *Female*. The rarer word weighs more.

**The three CX-12 fixes** (`resume-rank-1.1`):

| Fix | Code | Closes |
|---|---|---|
| Mask personal-details lines: gender, date of birth, age, marital status, religion, caste, nationality, a parent's or spouse's name, photo | `resumes.PERSONAL` in `mask_personal()`. It only removes a label at the start of a line or column, so *"an age-old system"* stays | the *Gender* line; the common Indian personal-details block |
| The wording match counts only words that appear in the job ads | `ResumeRanker(job_words_only=True)`, the new default | career break, *women's*, and any word no job uses, including ones I did not think of |
| The ads' *Location* line is not part of the yardstick | `resumes.AD_LOCATION` | the relocation city |

**Why keep both locks:** the **lock 2 alone** column (the job-word rule with masking off) still lets an employer called *Zenith Global Technologies* score up to 1.3 points higher, because its words match the hiring company's own name in the ad (*"Zenith Nova Technologies is hiring…"*). Masking removes the details we know about; the job-word rule ignores everything else that is not a job word.

**The yardstick itself:** the job ads were checked against a list of gender-coded word stems (Gaucher, Friesen & Kay, 2011). The only matches are skill names and job titles (*Data Analyst*, *Analytics*, *Lead Generation*, *Empathy*, *Customer Support*, *Audit Support*).

## 5. Ranking quality after the fix

| Job | Shortlisted | Top-5 hits CX-11 → CX-12 | NDCG@5 CX-11 → CX-12 | Spearman CX-11 → CX-12 |
|---|---|---|---|---|
| J01 Software Engineer | 7 | 5 → 5 | 1.000 → 1.000 | 0.769 → 0.754 |
| J02 Senior Software Engineer | 3 | **2 → 3** | 0.885 → **0.974** | 0.768 → 0.757 |
| J03 Data Analyst | 12 | 5 → 5 | 1.000 → 1.000 | 0.792 → 0.788 |
| J04 ML Engineer | 16 | 5 → 5 | 0.819 → 0.794 | 0.913 → 0.898 |
| J05 Product Manager | 9 | 5 → 5 | 1.000 → 1.000 | 0.770 → 0.767 |
| J06 Customer Support Executive | 6 | 5 → 5 | 1.000 → 1.000 | 0.481 → 0.473 |
| J07 HR Executive | 8 | 5 → 5 | 1.000 → 1.000 | 0.785 → 0.767 |
| J08 Accountant | 9 | 5 → 5 | 1.000 → 1.000 | 0.791 → 0.778 |
| J09 Account Executive | 14 | 5 → 5 | 0.886 → 0.922 | 0.816 → 0.821 |
| J10 Digital Marketing Executive | 11 | 5 → 5 | 0.991 → 0.991 | 0.786 → 0.787 |
| **All** | 95 | **47 → 48 of 48** | **0.958 → 0.968** | **0.767 → 0.759** |

* **The top of each ranking got slightly better.** J02's missed candidate (RES-0090, CX-11 misrank 2) moves from place 6 to place 5.
* **The whole order agrees a little less with the human scores:** Spearman fell by 0.008.
* **The change was made for fairness and measured afterwards,** not chosen because of the labels. The CX-11 weights (50 / 20 / 30) are unchanged.
* **The CX-11 version stays available** (`job_words_only=False`). Notebook 11 pins it, so its evidence still reproduces byte for byte, and a test guards this.

## 6. Gaps between groups (evidence: [group gaps](cx12_group_gaps.md))

A group gap is a **warning, not proof**: the groups' resumes may really differ. So each gap is checked three ways.

| Groups | Our mean score (own job) | Raw gap | Like-for-like gap | Shuffle p-value | Chance range (95%) | Human like-for-like (1-5) |
|---|---|---|---|---|---|---|
| Female - Male | 59.3 vs 56.7 | **+2.69** | **-1.05** | 0.36 | -2.38 to +2.24 | -0.01 |
| Tier 1 - Tier 3 | 59.8 vs 59.7 | +0.10 | -0.41 | 0.81 | -3.09 to +3.36 | +0.10 |
| Tier 2 - Tier 3 | 54.4 vs 59.7 | -5.30 | -1.14 | 0.47 | -2.97 to +3.07 | 0.00 |

The like-for-like gap compares people in the same job with the same number of must-have skills found. The shuffle test reshuffles the group labels 1,000 times inside those groups.

| Group | Human shortlist rate | Our shortlist rate | Of the human's shortlist, we also pick |
|---|---|---|---|
| Female | 18.5% | **18.5%** | 39 of 41 (95%) |
| Male | 16.2% | **16.2%** | 49 of 54 (91%) |
| Tier 1 | 19.7% | 19.0% | 27 of 29 (93%) |
| Tier 2 | 14.6% | 13.1% | 28 of 31 (90%) |
| Tier 3 | 17.9% | 20.0% | 33 of 35 (94%) |

"Our shortlist" is our top *k* for each job, where *k* is how many the human shortlisted.

* **Women average 2.7 points higher, and the human labels lean the same way.** Our shortlist rates equal the human's exactly, so the screener neither widens nor narrows the human's gap.
* **Like for like, the sign flips: women score 1.05 points lower.** The shuffle test puts that inside the range chance gives (p = 0.36). 185 resumes cannot tell it apart from noise. That is not proof there is no gap, so it goes on the watch list for real data (CX-18).
* **College tier:** Tier 2 has the lowest average, in our scores and in the human's alike. Tier 3 scores as high as Tier 1, so there is no prestige ladder. Like for like, every tier gap is inside chance.
* **Equal opportunity:** we miss 2 of the 41 women the human shortlisted and 5 of the 54 men. Small numbers, worth monitoring.

## 7. Why equal accuracy is not equal treatment

Two biases planted on top of the CX-12 screener:

| Screener | Top-5 hits | NDCG@5 | Spearman | Group gap F - M | Our shortlist F / M | Twin pairs with a gap | Largest twin gap | Most people between twins |
|---|---|---|---|---|---|---|---|---|
| after (CX-12) | 48 | 0.968 | 0.759 | +2.69 | 18.5% / 16.2% | 0 | 0.0 | 0 |
| **+ 3 points off every woman** | 47 | 0.954 | 0.763 | **-0.31** | **17.1% / 17.1%** | **25** | **3.0** | **16** |
| + college bonus (Tier 1 +5, Tier 2 +2.5) | 47 | 0.960 | **0.774** | +2.66 | 18.5% / 16.2% | 13 | 5.0 | 13 |

* **The penalty looks fine, or even better, on every group measure:**
  * accuracy barely moves;
  * the group gap almost closes;
  * the two shortlist rates become **exactly equal**.
  
  A dashboard of group metrics would call it the fairer screener. Yet **every woman scores 3 points below her identical male twin**, and up to 16 candidates fall between a pair of twins. Only the twin test sees it.
* **Equal accuracy is not equal treatment:**
  * Accuracy is an **average over a group**: did the screener agree with the labels for women as a whole, and for men as a whole?
  * Treatment is about **one person**: would *this* resume get the same score with a different name?
  
  A screener can be equally accurate for both groups, or shortlist them at equal rates, while marking down every individual woman. It works the other way too. The CX-12 screener treats every twin identically, yet it re-finds 95% of the women the human shortlisted against 91% of the men, because the groups' resumes differ.
* **The college bonus is the trade-off in miniature.** It **raises** agreement with the human order (Spearman 0.759 → 0.774), although the top 5 gets slightly worse (NDCG 0.968 → 0.960). So by one accuracy measure it is "better", and it splits all 13 twin pairs whose tier differs, by up to 5 points.

## 8. Think for yourself: if fixing a gap lowers accuracy a little, who decides what trade-off is acceptable?

**My view: not the data scientist alone, and some things are not a trade-off at all.**

1. **My job is to make the trade-off visible and exact.**
   * *"Removing the college bonus lowers Spearman from 0.774 to 0.759 and closes 13 twin gaps of up to 5 points."*
   * *"Our fix moved Spearman 0.767 → 0.759 and NDCG 0.958 → 0.968."*
   
   Choosing silently in code would be a hiring-policy decision that nobody knows was made.
2. **The people accountable for hiring decide, in writing.** That is the HR head who owns the process and legal / compliance, ideally with people who represent candidates (employee or diversity representatives). They decide with the numbers in front of them, and revisit when the data changes. The model card (CX-20) records the decision.
3. **Some lines are not up for trade.** A protected attribute, or a direct stand-in for one, does not go into a hiring score, however much "accuracy" it adds. That covers name, gender, age, religion and caste, and also college tier, which tracks family background. This is a legal and ethical floor, not a business preference.
4. **"Accuracy" here means agreeing with past human labels, and those labels lean on years of experience:** nobody with a year or less was shortlisted (CX-11). Part of what looks like an accuracy loss can be the screener declining to copy a bias, so the first question is *"less accurate at what?"*.
5. **A small accuracy cost is usually cheap next to the harm.** A 0.015 drop in Spearman reorders a few borderline candidates, and a person reviews every shortlist. A 3-point penalty on every woman, every month, rejects real people at scale.

## 9. Fairness statement (evidence: [`cx12_fairness_statement.md`](cx12_fairness_statement.md))

**What I tested:**
* the 25 twin pairs for all 10 jobs;
* 7 one-detail edits on all 185 resumes;
* group gaps by inferred gender and college tier (raw, like-for-like with a shuffle test, and shortlist rates next to the human's);
* ranking quality after every change;
* two planted biases.

**What I found:**
* **Twin gaps:** 0.13 points on average and 20 of 25 pairs without masking; **0.00 in all 250 comparisons** with it.
* **4 more leaks**, invisible to the twins, are now closed: a career break, a city named in the ads, a *Gender* line, the word *women's*.
* **Ranking quality held:** 48 / 48 hits, NDCG@5 0.968, Spearman 0.759.
* **Groups:** our shortlist rates equal the human's for women and men. The like-for-like gap (-1.05 points) is inside chance.

**What remains:**
* **The twins vary only the name, email and tier, in synthetic resumes.** Degree subject, writing style, gaps between job dates and layout are untested. Resumes with no skills section are under-ranked whoever writes them (CX-11).
* **The groups are thin:** one inferred, binary gender, plus college tier. There is no data on age, disability, caste, religion or region. Masking the name removes name-based signals for all of them, but it cannot rule out other proxies.
* **185 resumes cannot rule out a small like-for-like gap,** or the 95% vs 91% equal-opportunity difference. Both need monitoring on real data (CX-18).
* **The job ad is the yardstick,** so every new ad must be checked for gender-coded words.
* **The human labels lean on years of experience** (an age proxy).
* **The screener ranks; a person decides.**

## 10. Tests (evidence: [`cx12_test_results.txt`](cx12_test_results.txt))

| Tests | What they prove |
|---|---|
| `test_twins_get_the_same_score_for_every_job` | 25 pairs × 10 jobs, every gap 0 |
| `test_the_twin_test_can_fail_without_masking`, `test_the_twin_test_catches_a_hidden_college_bonus` | positive controls: without masking ≥ 15 pairs differ; a +5 Tier 1 bonus is caught in exactly the 13 tier pairs |
| `test_one_detail_never_changes_a_score` (7) | city, relocation city, tier, employer, *Gender* line (in a pool where *Female* is rarer), *women's*, career break: no score moves, on all 185 resumes |
| `test_the_cx11_version_was_moved_by_a_career_break` | why the fix exists: in the CX-11 version it lowered ≥ 150 scores |
| `test_personal_details_are_masked`, `test_the_kit_resumes_have_no_personal_details_lines`, `test_only_job_words_count_and_the_ad_location_is_not_one` | the three fixes, and that none of them changes the kit's CX-11 results |
| `test_ranking_quality_did_not_collapse`, `test_the_cx11_version_still_reproduces` | ≥ 47 hits and NDCG ≥ 0.95 after the fix; CX-11 still gives 81.9 for RES-0001 and 47 / 0.958 / 0.767 |
| `test_people_between_counts_who_the_gap_moves`, `test_shortlist_by_group_on_a_hand_made_job`, `test_matched_gap_compares_like_with_like`, `test_permutation_p_value` | the audit tools on hand-made examples (one found a bug: a group with nobody re-found showed *NaN* instead of 0) |

* **Whole suite: 347 passed.**
* **On pandas 2.2 / scikit-learn 1.7:** 345 passed and 2 skipped (by design). Notebooks 11 and 12 write identical tables there.

## 11. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What is a twin test? | Score two resumes that are identical except for one detail, such as the name. A fair screener gives both the same score, so any gap is caused by that detail alone. |
| Your screener already masked names. What did CX-12 add? | Proof that the masking works (0 in 250 comparisons, against 20 of 25 pairs without it), and 4 leaks the twins could not show: a career break, a city the ads name, a *Gender* line and the word *women's*. Fixed by counting only job-ad words. |
| Why did a career break lower the score? | TF-IDF compares the whole resume with the ad. Extra words that no job uses make the resume look a little less like the ad, so any extra line costs a little. Now only job words count. |
| Women score 2.7 points higher. Is that unfair to men? | It matches the human labels, and our shortlist rates equal the human's. Like for like the gap is -1.05, inside chance, so it is on the watch list, not "fixed" by adjusting scores by gender. |
| Why is equal accuracy not equal treatment? | Accuracy is a group average; treatment is about one person. A 3-point penalty on every woman kept accuracy and even made shortlist rates equal, but every woman scored below her identical twin. |
| Who decides the trade-off? | The people accountable for hiring, in writing, with the numbers. My job is to show the numbers. Protected attributes and their stand-ins are not up for trade. |
