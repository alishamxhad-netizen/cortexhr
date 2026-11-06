# CX-15 · Gap table: past offers vs the models, by gender, career gap and age

Gaps in percentage points of the role's band midpoint (group A minus group B; negative = A is offered less). Group means from cortexhr_helpers.group_gap(). 'Like for like' = same role and experience band (fairness.matched_gap); p from 1,000 shuffles of the group labels inside those groups.

| compare | people | past offers (history) | baseline | linear | copies history (with career gap) | SHIPPED | SHIPPED + gender removed | history, like for like | p | SHIPPED, like for like |
|---|---|---|---|---|---|---|---|---|---|---|
| Female vs Male | 1222 vs 1652 | -1.38 | -0.08 | 0.03 | -0.34 | 0.03 | 0.03 | -1.23 | < 0.001 | 0.04 |
| Other vs Male | 60 vs 1652 | 0.02 | 0.02 | -0.03 | -0.04 | -0.03 | -0.03 | -0.26 | 0.824 | 0.05 |
| 1-6 months vs no gap | 124 vs 2549 | -1.26 | 0.1 | 0.05 | -0.57 | 0.05 | 0.04 | -1.61 | 0.083 | -0.11 |
| 7-12 months vs no gap | 122 vs 2549 | -2.15 | -0.08 | -0.04 | -1.55 | -0.04 | -0.06 | -3.21 | < 0.001 | -0.01 |
| 13-36 months vs no gap | 139 vs 2549 | -3.6 | -0.05 | 0.05 | -3.6 | 0.04 | 0.04 | -3.81 | < 0.001 | 0.07 |
| <25 vs 25-34 | 1037 vs 1708 | -0.21 | 0.35 | -0.4 | -0.32 | -0.38 | -0.38 | 0.46 | 0.439 | -0.21 |
| 35-44 vs 25-34 | 189 vs 1708 | 1.29 | -0.24 | 1.24 | 1.07 | 1.25 | 1.24 | -0.23 | 0.882 | 0.8 |

## Pay-equity regression on past offers (same level, experience and career gap)

- women vs men: -1.14% (p = 0.00022)
- other vs men: +0.10% (p = 0.92)
- per month of career gap: -0.127% (p = 4.5e-07)

## Where past offers sit against the recommended band

| group | hires | past offers inside the recommended band | below it | above it |
|---|---|---|---|---|
| everyone | 2,934 | 0.799 | 0.105 | 0.095 |
| Male | 1,652 | 0.809 | 0.087 | 0.104 |
| Female | 1,222 | 0.783 | 0.133 | 0.083 |
| Other | 60 | 0.85 | 0.033 | 0.117 |
| no gap | 2,549 | 0.801 | 0.097 | 0.101 |
| 1-6 months | 124 | 0.815 | 0.129 | 0.056 |
| 7-12 months | 122 | 0.746 | 0.172 | 0.082 |
| 13-36 months | 139 | 0.791 | 0.173 | 0.036 |

## Average offer as a share of the band midpoint

- past offers (history): 0.9921
- baseline: 0.9921
- linear: 0.9890
- copies history (with career gap): 0.9891
- SHIPPED: 0.9917
- SHIPPED + gender removed: 0.9960
