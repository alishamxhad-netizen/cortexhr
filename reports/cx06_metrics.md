# CX-06 · Payroll detector: metrics (catch_rate vs unlock_CX-06)

| detector | flagged | real | caught | precision | recall |
|---|---|---|---|---|---|
| A · benchmark forest (kit's 6 columns, 2.5%) | 184 | 100 | 41 | 0.223 | 0.410 |
| B · my forest alone (9 ratios, 2.5%) | 184 | 100 | 81 | 0.440 | 0.810 |
| C · the 3 required rules only | 28 | 100 | 28 | 1.000 | 0.280 |
| D · all rules only | 100 | 100 | 100 | 1.000 | 1.000 |
| E · rules OR my forest (final) | 203 | 100 | 100 | 0.493 | 1.000 |

Benchmark (anomaly_baselines): precision 0.217, recall 0.400, 184 flagged.

## Per error type

| error type | injected | reason code(s) | precision (that reason) | recall: benchmark forest | recall: my forest alone | recall: rules only | recall: rules + forest |
|---|---|---|---|---|---|---|---|
| DOUBLE_PAYMENT | 15 | DUPLICATE_PAYMENT | 1.00 | 0% | 0% | 100% | 100% |
| MISSED_DEDUCTION | 15 | PF_NOT_DEDUCTED | 1.00 | 7% | 100% | 100% | 100% |
| NEGATIVE_NET | 8 | NEGATIVE_NET_PAY | 1.00 | 100% | 100% | 100% | 100% |
| OVERTIME_SPIKE | 15 | OVERTIME_ABOVE_CAP / OVERTIME_PAY_MISMATCH | 1.00 | 80% | 100% | 100% | 100% |
| ROLE_MISMATCH | 15 | FIXED_PAY_JUMP | 1.00 | 0% | 100% | 100% | 100% |
| STALE_SALARY | 12 | GROSS_BELOW_EXPECTED | 1.00 | 0% | 67% | 100% | 100% |
| WRONG_DECIMAL | 15 | GROSS_ABOVE_NORM | 1.00 | 100% | 100% | 100% | 100% |
| ZERO_PAY | 5 | ZERO_PAY | 1.00 | 100% | 100% | 100% | 100% |
| ALL 8 TYPES | 100 | + STATISTICAL_OUTLIER | 0.49 | 41% | 81% | 100% | 100% |

## Precision per reason code

| reason_code | flags | real_errors | precision | matches_type | precision_for_that_type |
|---|---|---|---|---|---|
| DUPLICATE_PAYMENT | 15 | 15 | 1.00 | DOUBLE_PAYMENT | 1.00 |
| NEGATIVE_NET_PAY | 8 | 8 | 1.00 | NEGATIVE_NET | 1.00 |
| ZERO_PAY | 5 | 5 | 1.00 | ZERO_PAY | 1.00 |
| FIXED_PAY_JUMP | 15 | 15 | 1.00 | ROLE_MISMATCH | 1.00 |
| GROSS_ABOVE_NORM | 15 | 15 | 1.00 | WRONG_DECIMAL | 1.00 |
| GROSS_BELOW_EXPECTED | 12 | 12 | 1.00 | STALE_SALARY | 1.00 |
| OVERTIME_ABOVE_CAP | 8 | 8 | 1.00 | OVERTIME_SPIKE | 1.00 |
| OVERTIME_PAY_MISMATCH | 7 | 7 | 1.00 | OVERTIME_SPIKE | 1.00 |
| PF_NOT_DEDUCTED | 15 | 15 | 1.00 | MISSED_DEDUCTION | 1.00 |
| STATISTICAL_OUTLIER | 103 | 0 | 0.00 | (none) | 0.00 |

## Review lists

| list | payslips (18 runs) | per run | real errors | precision |
|---|---|---|---|---|
| Fix before payment (all rule hits) | 100 | 5.6 | 100 | 1.00 |
| Have a look (forest only, top 5 per run) | 66 | 3.7 | 0 | 0.00 |
