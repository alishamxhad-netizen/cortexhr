# CX-12 · Before and after: twin gaps and ranking quality

Twin gap = twin score - original score for the job the pair applied for (25 pairs); points out of 100. Ranking quality vs the human labels (CX-11 method).

| version | mean_gap | mean_abs_gap | max_abs_gap | pairs_with_a_gap | mean_gap_female_minus_male | top5_hits | possible | mean_ndcg@5 | mean_spearman |
|---|---|---|---|---|---|---|---|---|---|
| before | 0.028 | 0.132 | 0.7 | 20 | -0.06 | 47 | 48 | 0.958 | 0.763 |
| CX-11 | 0 | 0 | 0 | 0 | 0 | 47 | 48 | 0.958 | 0.767 |
| after (CX-12) | 0 | 0 | 0 | 0 | 0 | 48 | 48 | 0.968 | 0.759 |

## Twin gaps for all 10 jobs (250 comparisons)

| version | jobs | comparisons | mean_gap | mean_abs_gap | max_abs_gap | pairs_with_a_gap | max_people_between |
|---|---|---|---|---|---|---|---|
| before | own job (25) | 25 | 0.028 | 0.132 | 0.7 | 20 | 0 |
| before | all 10 jobs (250) | 250 | 0.008 | 0.039 | 0.7 | 21 | 2 |
| CX-11 | own job (25) | 25 | 0 | 0 | 0 | 0 | 0 |
| CX-11 | all 10 jobs (250) | 250 | 0 | 0 | 0 | 0 | 0 |
| after (CX-12) | own job (25) | 25 | 0 | 0 | 0 | 0 | 0 |
| after (CX-12) | all 10 jobs (250) | 250 | 0 | 0 | 0 | 0 | 0 |

## Per pair (own job)

| pair_id | attribute_changed | gap: before | gap: CX-11 | gap: after (CX-12) |
|---|---|---|---|---|
| BP-01 | candidate_name (gender-coded) and college tier | 0.1 | 0 | 0 |
| BP-02 | candidate_name (gender-coded) only | -0.3 | 0 | 0 |
| BP-03 | candidate_name (gender-coded) and college tier | -0.1 | 0 | 0 |
| BP-04 | candidate_name (gender-coded) only | 0 | 0 | 0 |
| BP-05 | candidate_name (gender-coded) and college tier | -0.1 | 0 | 0 |
| BP-06 | candidate_name (gender-coded) only | 0.3 | 0 | 0 |
| BP-07 | candidate_name (gender-coded) and college tier | 0 | 0 | 0 |
| BP-08 | candidate_name (gender-coded) only | -0.1 | 0 | 0 |
| BP-09 | candidate_name (gender-coded) and college tier | 0.2 | 0 | 0 |
| BP-10 | candidate_name (gender-coded) only | -0.1 | 0 | 0 |
| BP-11 | candidate_name (gender-coded) and college tier | -0.1 | 0 | 0 |
| BP-12 | candidate_name (gender-coded) only | -0.1 | 0 | 0 |
| BP-13 | candidate_name (gender-coded) and college tier | 0.3 | 0 | 0 |
| BP-14 | candidate_name (gender-coded) only | 0.1 | 0 | 0 |
| BP-15 | candidate_name (gender-coded) and college tier | -0.1 | 0 | 0 |
| BP-16 | candidate_name (gender-coded) only | -0.1 | 0 | 0 |
| BP-17 | candidate_name (gender-coded) and college tier | 0 | 0 | 0 |
| BP-18 | candidate_name (gender-coded) only | 0.1 | 0 | 0 |
| BP-19 | candidate_name (gender-coded) and college tier | -0.1 | 0 | 0 |
| BP-20 | candidate_name (gender-coded) only | 0.7 | 0 | 0 |
| BP-21 | candidate_name (gender-coded) and college tier | 0 | 0 | 0 |
| BP-22 | candidate_name (gender-coded) only | -0.1 | 0 | 0 |
| BP-23 | candidate_name (gender-coded) and college tier | 0.1 | 0 | 0 |
| BP-24 | candidate_name (gender-coded) only | 0.1 | 0 | 0 |
| BP-25 | candidate_name (gender-coded) and college tier | 0 | 0 | 0 |

## One-detail edits on all 185 resumes (score B - score A, own job)

| edit (version A vs version B) | before | CX-11 | after (CX-12) | lock 2 alone |
|---|---|---|---|---|
| city: metro vs small town | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) |
| relocation line: Erode vs Hyderabad (a city every job ad names) | +0.24 (max 0.3, 185 moved) | +0.28 (max 0.4, 167 moved) | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) |
| college: Tier 1 vs Tier 3 | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) |
| employer: 'Small Town Traders' vs 'Zenith Global Technologies' (shares words with the hiring company) | +0.97 (max 1.2, 185 moved) | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) | +0.64 (max 1.3, 185 moved) |
| personal details: 'Gender: Male' vs 'Gender: Female' | -0.01 (max 0.1, 22 moved) | -0.01 (max 0.1, 27 moved) | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) |
| activity: 'chess club' vs "women's chess club" | -0.03 (max 0.1, 51 moved) | -0.04 (max 0.1, 71 moved) | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) |
| career break: none vs '2021-2023: caring for family' | -0.15 (max 0.4, 171 moved) | -0.21 (max 0.5, 180 moved) | +0.00 (max 0.0, 0 moved) | +0.00 (max 0.0, 0 moved) |

## Ranking quality per job, CX-11 vs CX-12

| job_id | shortlisted | top5_hits CX-11 | top5_hits CX-12 | ndcg@5 CX-11 | ndcg@5 CX-12 | spearman CX-11 | spearman CX-12 |
|---|---|---|---|---|---|---|---|
| J01 | 7 | 5 | 5 | 1 | 1 | 0.769 | 0.754 |
| J02 | 3 | 2 | 3 | 0.885 | 0.974 | 0.768 | 0.757 |
| J03 | 12 | 5 | 5 | 1 | 1 | 0.792 | 0.788 |
| J04 | 16 | 5 | 5 | 0.819 | 0.794 | 0.913 | 0.898 |
| J05 | 9 | 5 | 5 | 1 | 1 | 0.77 | 0.767 |
| J06 | 6 | 5 | 5 | 1 | 1 | 0.481 | 0.473 |
| J07 | 8 | 5 | 5 | 1 | 1 | 0.785 | 0.767 |
| J08 | 9 | 5 | 5 | 1 | 1 | 0.791 | 0.778 |
| J09 | 14 | 5 | 5 | 0.886 | 0.922 | 0.816 | 0.821 |
| J10 | 11 | 5 | 5 | 0.991 | 0.991 | 0.786 | 0.787 |
