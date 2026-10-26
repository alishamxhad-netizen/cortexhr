# CX-06 · Examples of flags the rules caught

| reason_code | payroll_item_id | employee_id | month | what_the_clerk_sees | rules_fired | error_type |
|---|---|---|---|---|---|---|
| DUPLICATE_PAYMENT | PI-D00008 | EMP-0218 | 2025-05-01 | 2nd payslip for EMP-0218 in 2025-05: net Rs 157,943 would be paid twice | DUPLICATE_PAYMENT | DOUBLE_PAYMENT |
| NEGATIVE_NET_PAY | PI-000493 | EMP-0209 | 2025-05-01 | TDS Rs 235,903 is more than gross Rs 193,443: net Rs -44,460 | NEGATIVE_NET_PAY | NEGATIVE_NET |
| ZERO_PAY | PI-001866 | EMP-0540 | 2025-08-01 | 31 payable days but gross Rs 0 (fixed pay Rs 37,945) | ZERO_PAY+TOTALS_DO_NOT_ADD_UP | ZERO_PAY |
| FIXED_PAY_JUMP | PI-000388 | EMP-0004 | 2025-05-01 | fixed pay Rs 322,208 vs usual Rs 103,938 (3.1x) | FIXED_PAY_JUMP+TOTALS_DO_NOT_ADD_UP | ROLE_MISMATCH |
| GROSS_ABOVE_NORM | PI-001855 | EMP-0526 | 2025-08-01 | gross Rs 565,882 vs re-calculated Rs 56,588 (10.00x) | GROSS_ABOVE_NORM+TOTALS_DO_NOT_ADD_UP | WRONG_DECIMAL |
| GROSS_BELOW_EXPECTED | PI-000585 | EMP-0375 | 2025-05-01 | gross Rs 126,527 vs re-calculated Rs 143,781 (0.88x) | GROSS_BELOW_EXPECTED+TOTALS_DO_NOT_ADD_UP | STALE_SALARY |
| OVERTIME_ABOVE_CAP | PI-000154 | EMP-0302 | 2025-04-01 | 81 overtime hours (cap 50), overtime pay Rs 46,397 | OVERTIME_ABOVE_CAP+OVERTIME_PAY_MISMATCH | OVERTIME_SPIKE |
| OVERTIME_PAY_MISMATCH | PI-000701 | EMP-0535 | 2025-05-01 | overtime pay Rs 18,674 for 48 h; 2x rate gives Rs 14,005 | OVERTIME_PAY_MISMATCH | OVERTIME_SPIKE |
| PF_NOT_DEDUCTED | PI-000223 | EMP-0412 | 2025-04-01 | PF Rs 0; this person's usual PF is Rs 1,800 | PF_NOT_DEDUCTED | MISSED_DEDUCTION |
