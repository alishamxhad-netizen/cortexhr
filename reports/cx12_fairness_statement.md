# CX-12 · Fairness statement for the resume screener (resume-rank-1.1)

**What I tested**
- The kit's **25 twin pairs** (same resume; only the gender-coded name and email differ, and in 13 pairs the college tier), scored for all 10 jobs (250 comparisons), before and after the fixes.
- **7 one-detail edits made to all 185 resumes** (city, college tier, employer, a relocation city, a *Gender* line, the word *women's*, a career break).
- **Group gaps by inferred gender and college tier** (from `unlock_CX-12`, used only to measure): average scores, shortlist rates next to the human's, a like-for-like gap with a shuffle test, and the share of the human's shortlist we also pick.
- **Ranking quality** against the human labels after every change.
- **Two planted biases** (positive controls), to show the tests can fail.

**What I found**
- **Before** (no masking), 20 of 25 twin pairs scored differently for their own job: mean |gap| 0.13 points, largest 0.7.
- **After**, the gap is **0.00 in all 250 comparisons** (it already was in CX-11, which masked the text).
- The one-detail edits found 4 leaks the twins could not show: a career-break line (up to 0.5 points), a city named in the job ads (0.4), a *Gender: Female* line and the word *women's* (0.1 each). CX-12 closes all of them: personal-details lines are masked, the wording match counts only job-ad words, and the ads' location line is ignored.
- **Ranking quality held:** top-5 hits 47 → 48 of 48, NDCG@5 0.958 → 0.968, Spearman 0.767 → 0.759.
- **Groups:** women average +2.7 points; the human labels show the same direction, and our shortlist rates equal the human's (women 18.5%, men 16.2%). Like for like (same job, same must-have skills) the gap is -1.05 points, inside the range chance gives (p = 0.36).

**What remains**
- **The twins test only names, emails and college tier, in synthetic resumes.** Other proxies are untested: degree subject, writing style, gaps between job dates, resume layout. Resumes with no skills section are under-ranked (CX-11), whoever writes them.
- **The groups are thin:** one inferred, binary gender (from names), and college tier. No data on age, disability, caste, religion or region. Masking the name removes name-based signals for all of these, but it cannot prove the absence of other proxies.
- **185 resumes are too few to rule out a small like-for-like gap:** -1.05 points, chance range (-2.38, 2.24). Of the human's shortlist we re-find 95% of women and 91% of men. Both should be monitored on real data (CX-18).
- **The yardstick is the job ad.** Checked against a list of gender-coded words (Gaucher, Friesen & Kay, 2011), the 10 ads match only skill names and titles. A new ad must be checked the same way, because its words decide what counts.
- **The human labels lean on years of experience** (an age proxy), so "accuracy" partly rewards copying that lean.
- **The screener ranks; a person decides.** Small score differences are not meaningful.
