# CX-12 · Group gaps (protected attributes from unlock_CX-12, used only to measure)

Own-job scores of the CX-12 screener. Like-for-like = same job and same number of must-have skills found; p-value from 1,000 shuffles of the group labels inside those groups.

| groups | our mean score | raw gap (points) | like-for-like gap (points) | shuffle p-value | chance range (95%) | human score raw gap (1-5) | human like-for-like (1-5) |
|---|---|---|---|---|---|---|---|
| Female - Male | 59.3 vs 56.7 | 2.69 | -1.05 | 0.36 | (-2.38, 2.24) | 0.09 | -0.01 |
| Tier 1 - Tier 3 | 59.8 vs 59.7 | 0.1 | -0.41 | 0.809 | (-3.09, 3.36) | 0.11 | 0.1 |
| Tier 2 - Tier 3 | 54.4 vs 59.7 | -5.3 | -1.14 | 0.467 | (-2.97, 3.07) | -0.12 | 0 |

## Shortlist rates next to the human's

Our shortlist = our top k per job, k = how many the human shortlisted.

| group | labelled | human_shortlist_rate | our_shortlist_rate | human_shortlisted | we_also_shortlisted | share_we_also_shortlisted |
|---|---|---|---|---|---|---|
| Female | 222 | 0.185 | 0.185 | 41 | 39 | 0.951 |
| Male | 333 | 0.162 | 0.162 | 54 | 49 | 0.907 |
| Tier 1 | 147 | 0.197 | 0.19 | 29 | 27 | 0.931 |
| Tier 2 | 213 | 0.146 | 0.131 | 31 | 28 | 0.903 |
| Tier 3 | 195 | 0.179 | 0.2 | 35 | 33 | 0.943 |

## Planted biases: equal accuracy is not equal treatment

| screener | top-5 hits | NDCG@5 | Spearman | group gap F - M | our shortlist F / M | also shortlisted F / M | twin pairs with a gap | largest twin gap | most people between twins (own job) |
|---|---|---|---|---|---|---|---|---|---|
| after (CX-12) | 48 | 0.968 | 0.759 | 2.69 | 0.185 / 0.162 | 0.95 / 0.91 | 0 | 0 | 0 |
| + penalty: -3 for every woman | 47 | 0.954 | 0.763 | -0.31 | 0.171 / 0.171 | 0.90 / 0.94 | 25 | 3 | 16 |
| + college bonus: Tier 1 +5, Tier 2 +2.5 | 47 | 0.96 | 0.774 | 2.66 | 0.185 / 0.162 | 0.95 / 0.93 | 13 | 5 | 13 |
