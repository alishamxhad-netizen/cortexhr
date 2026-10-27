# CX-07 · Money at risk: my estimate vs the CX-06 answer key

| error type | errors | my_estimate | true_amount | median_error |
|---|---|---|---|---|
| DOUBLE_PAYMENT | 15 | Rs 14,12,955 | Rs 14,12,955 | +0% |
| MISSED_DEDUCTION | 15 | Rs 24,924 | Rs 26,615 | +0% |
| NEGATIVE_NET | 8 | Rs 11,87,248 | Rs 11,30,394 | +0% |
| OVERTIME_SPIKE | 15 | Rs 1,75,063 | Rs 3,16,971 | -61% |
| ROLE_MISMATCH | 15 | Rs 30,29,990 | Rs 29,38,083 | +3% |
| STALE_SALARY | 12 | Rs 1,70,980 | Rs 1,70,980 | +0% |
| WRONG_DECIMAL | 15 | Rs 1,49,63,567 | Rs 1,49,63,567 | +0% |
| ZERO_PAY | 5 | Rs 5,11,010 | Rs 5,62,118 | -4% |
| ALL 100 | 100 | Rs 2,14,75,737 | Rs 2,15,21,684 | -0% |

## Real error money found by review order

| reviews | by money at risk (mine) | proven first, each part by money | proven first, then most unusual (CX-06) | most unusual first (forest score) |
|---|---|---|---|---|
| after 5 reviews | 42% | 42% | 20% | 20% |
| after 10 reviews | 62% | 62% | 48% | 48% |
| after 20 reviews | 71% | 79% | 68% | 68% |
| after 50 reviews | 84% | 96% | 83% | 78% |
| after 100 reviews | 96% | 100% | 100% | 84% |
