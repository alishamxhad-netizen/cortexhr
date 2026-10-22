# CX-04 · Metrics table (out-of-fold, binary_report, top 10%)

| metric | baseline (balanced LR) | calibrated LR | random list (expected) | what it means |
|---|---|---|---|---|
| roc_auc | 0.711 | 0.712 | 0.500 | Pick one leaver and one stayer at random: how often the leaver gets the higher score (coin flip = 0.50). |
| pr_auc | 0.334 | 0.337 | 0.146 | Walking down the ranked list from the top, the average share of people met who really leave. |
| precision_at_top | 0.361 | 0.387 | 0.146 | Of the top 10% (238 people), the share who really left. |
| recall_at_top | 0.246 | 0.264 | 0.100 | Of all 349 leavers, the share found inside that top 10%. |
| f1_at_top | 0.293 | 0.313 | 0.119 | One number that balances the two above; only useful for comparing models. |
| base_rate | 0.146 | 0.146 | 0.146 | Share of everyone who left = the hit rate of a random list. |

## Baseline per fold (mean, sd)

|  | roc_auc | pr_auc | precision_at_top | recall_at_top | f1_at_top | base_rate |
|---|---|---|---|---|---|---|
| mean | 0.711 | 0.346 | 0.374 | 0.252 | 0.301 | 0.146 |
| std | 0.023 | 0.048 | 0.055 | 0.038 | 0.045 | 0.001 |

## Risk bands (baseline scores)

| band | employees | share_of_employees | real_leavers | leave_rate | share_of_all_leavers | lift_vs_average | score_min | score_max |
|---|---|---|---|---|---|---|---|---|
| High | 239 | 10.0% | 86 | 36.0% | 24.6% | 2.46x | 0.775 | 0.992 |
| Medium | 476 | 20.0% | 109 | 22.9% | 31.2% | 1.56x | 0.531 | 0.775 |
| Low | 1668 | 70.0% | 154 | 9.2% | 44.1% | 0.63x | 0.0 | 0.531 |
| Total | 2383 | 100.0% | 349 | 14.6% | 100.0% | 1.0x | 0.0 | 0.992 |
