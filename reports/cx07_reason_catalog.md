# CX-07 · Reason codes: one example sentence for every kind of flag

| source_dataset | kind | reason_code | signal | flags | example_sentence |
|---|---|---|---|---|---|
| payroll | proven | GROSS_ABOVE_NORM |  | 15 | Gross pay of Rs 28,23,641 is 10 times what fixed pay, overtime and bonus add up to (Rs 2,82,364). |
| payroll | proven | NEGATIVE_NET_PAY |  | 8 | Tax deducted (Rs 6,86,445) is more than gross pay (Rs 5,14,201), so take-home pay is minus Rs 1,74,244. |
| payroll | proven | FIXED_PAY_JUMP |  | 15 | Fixed pay of Rs 6,83,082 is 3.1 times this employee's usual Rs 2,20,349. |
| payroll | please check | STATISTICAL_OUTLIER | extra pay | 91 | A sales incentive of Rs 4,51,937 makes gross pay Rs 7,30,910, 2.6 times fixed pay for the days paid; please confirm it was approved. |
| payroll | proven | DUPLICATE_PAYMENT |  | 15 | This is a second payslip for EMP-0112 for October 2025, so net pay of Rs 2,72,123 would be paid twice. |
| payroll | proven | ZERO_PAY |  | 5 | Nothing was paid for April 2026 although 29 days are payable at a fixed pay of Rs 2,01,832 a month. |
| payroll | proven | GROSS_BELOW_EXPECTED |  | 12 | Gross pay of Rs 2,32,085 is 12% less than fixed pay for the 31 paid days (Rs 2,63,733), with nothing else to explain it. |
| payroll | proven | OVERTIME_ABOVE_CAP |  | 8 | 99 overtime hours were paid (Rs 49,282), but the monthly cap is 50 hours. |
| payroll | please check | STATISTICAL_OUTLIER | deductions | 11 | Deductions take 39% of gross pay (Rs 17,000 of Rs 43,542), more than this employee's usual 5%; please check the tax deducted. |
| payroll | please check | STATISTICAL_OUTLIER | fixed pay | 1 | Fixed pay of Rs 45,420 is 16% above this employee's usual Rs 39,189; please confirm the pay change. |
| payroll | proven | OVERTIME_PAY_MISMATCH |  | 7 | Overtime pay of Rs 18,674 for 48 hours should be Rs 14,005 at double the hourly rate. |
| payroll | proven | PF_NOT_DEDUCTED |  | 15 | No provident fund was deducted, although this employee normally pays Rs 1,800 a month. |
| attendance | proven | NO_ATTENDANCE |  | 15 | No attendance was recorded in September 2026 and the 21 scheduled days are not covered by paid leave. |
| attendance | proven | IMPOSSIBLE_HOURS |  | 38 | An average of 15.1 hours a day for every day present in September 2026 is not humanly possible. |
| attendance | proven | FREQUENT_LATE |  | 30 | Late 13 times in 21 days present in September 2026. |
| attendance | proven | LONG_UNPAID_ABSENCE |  | 46 | 13 working days in a row were unpaid absence in August 2026. |
| attendance | please check | PATTERN_SHIFT | half days | 42 | 3 unpaid half days in March 2026, against a usual 0; please check the leave records. |
| attendance | please check | PATTERN_SHIFT | hours | 52 | Worked an average of 4.5 hours a day present, against a usual 8.7 for this employee; please check the time records. |
| attendance | please check | PATTERN_SHIFT | presence | 9 | Present or on paid leave on 55% of scheduled days in April 2025, against a usual 100%; please check the attendance records. |
| attendance | please check | PATTERN_SHIFT | late | 3 | Late on 100% of days present in September 2026 (1 of 1), against a usual 5%; please check the time records. |
| attendance | please check | PATTERN_SHIFT | overtime | 13 | 22 overtime hours in November 2025, against a usual 16; please confirm they were approved. |

## How money at risk is estimated (payroll)

| reason_code | flags | total | median | how it is estimated | who would lose it |
|---|---|---|---|---|---|
| GROSS_ABOVE_NORM | 15 | Rs 1,49,63,567 | Rs 8,86,977 | gross paid minus re-calculated gross | company |
| STATISTICAL_OUTLIER | 103 | Rs 1,13,22,211 | Rs 51,093 | the rupee amount behind the unusual signal (e.g. the bonus), to verify | to verify |
| FIXED_PAY_JUMP | 15 | Rs 30,29,990 | Rs 1,71,059 | the difference from the usual fixed pay, for the days paid | company |
| DUPLICATE_PAYMENT | 15 | Rs 14,12,955 | Rs 77,018 | the whole net pay of the second payslip | company |
| NEGATIVE_NET_PAY | 8 | Rs 11,87,248 | Rs 69,061 | tax deducted above this employee's usual tax rate | employee |
| ZERO_PAY | 5 | Rs 5,11,010 | Rs 54,122 | the take-home the employee should have got (re-calculated gross less usual deductions) | employee |
| GROSS_BELOW_EXPECTED | 12 | Rs 1,70,980 | Rs 9,940 | re-calculated gross minus gross paid | employee |
| OVERTIME_ABOVE_CAP | 8 | Rs 1,55,278 | Rs 21,314 | overtime pay above what 50 hours at double rate allow | company |
| PF_NOT_DEDUCTED | 15 | Rs 24,924 | Rs 1,800 | the provident fund that should have been deducted | PF account / compliance |
| OVERTIME_PAY_MISMATCH | 7 | Rs 19,785 | Rs 3,236 | overtime paid minus 2 x hourly rate x hours | company |

## Tie-breakers (same reason, same money)

| sort by | highest first |
|---|---|
| money_at_risk | True |
| share_of_usual_pay | True |
| rule_flag | True |
| anomaly_score | True |
| period | True |
| record_id | False |
