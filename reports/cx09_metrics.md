# CX-09 · Intent classifier: metrics

**Test set (132 messages): accuracy 0.788, macro F1 0.785.** With the 0.4 threshold the model answers 67% of messages and is right in 91% of those.

## What a user gets (whole chatbot, test set)

| outcome | test messages | share |
|---|---|---|
| right answer | 82 | 0.621 |
| polite fallback | 42 | 0.318 |
| wrong answer | 8 | 0.061 |

## Model choice: grouped cross-validation on the training set

| variant | grouped CV accuracy | sd |
|---|---|---|
| words + basic cleaning | 0.811 | 0.040 |
| words + basic cleaning + swap fixer | 0.830 | 0.044 |
| words + characters + basic cleaning | 0.853 | 0.036 |
| words + characters + any-edit fixer (my first version) | 0.850 | 0.042 |
| words + characters + swap fixer + filler removal | 0.833 | 0.051 |
| FINAL: words + characters + swap fixer, C=10 | 0.858 | 0.043 |
| final with C=1 | 0.846 | 0.039 |
| final with C=30 | 0.859 | 0.043 |

Ordinary (un-grouped) CV for the final model: 0.994 (near-copies on both sides of the split).

## Threshold: out-of-fold training predictions

| threshold | answered | right when answered | wrong answers | fallbacks | cost (3 x wrong + fallbacks) |
|---|---|---|---|---|---|
| 0.1 | 97% | 88% | 102 | 27 | 333 |
| 0.15 | 93% | 89% | 86 | 56 | 314 |
| 0.2 | 90% | 91% | 67 | 85 | 286 |
| 0.25 | 88% | 93% | 54 | 107 | 269 |
| 0.3 | 86% | 93% | 49 | 120 | 267 |
| 0.35 | 84% | 95% | 39 | 140 | 257 |
| 0.4 | 82% | 95% | 35 | 153 | 258 |
| 0.45 | 80% | 96% | 28 | 175 | 259 |
| 0.5 | 76% | 97% | 18 | 206 | 260 |
| 0.55 | 72% | 98% | 12 | 239 | 275 |
| 0.6 | 69% | 98% | 9 | 264 | 291 |
| 0.65 | 64% | 99% | 7 | 307 | 328 |
| 0.7 | 59% | 99% | 3 | 349 | 358 |

## Most confused pairs

| pair | test set | training (out-of-fold) | total |
|---|---|---|---|
| chitchat vs help | 2 | 16 | 18 |
| greet vs help | 0 | 9 | 9 |
| reimbursement_policy vs tax_declaration | 0 | 8 | 8 |
| my_department vs team_members | 1 | 6 | 7 |
| payslip_date vs tax_declaration | 0 | 7 | 7 |
| salary_of_other vs tax_declaration | 0 | 6 | 6 |
| attendance_summary vs unusual_attendance | 0 | 5 | 5 |
| out_of_scope vs payslip_date | 0 | 5 | 5 |

## Every test error

| message | true intent | predicted | confidence | what the user gets |
|---|---|---|---|---|
| my team name | my_department | team_members | 0.85 | WRONG ANSWER |
| how many days notice do I need to serve | notice_period_policy | wfh_policy | 0.67 | WRONG ANSWER |
| what are the rules on taking leave | hr_policy_leave | working_hours | 0.56 | WRONG ANSWER |
| who do I ask for benefits help | who_to_contact | help | 0.51 | WRONG ANSWER |
| ok thanks bye | goodbye | thanks | 0.48 | WRONG ANSWER |
| evaluate this cv for Accountant | resume_score_request | salary_band_query | 0.43 | WRONG ANSWER |
| who is leading the ipl | out_of_scope | my_manager | 0.43 | WRONG ANSWER |
| what should I call you | chitchat | salary_band_query | 0.41 | WRONG ANSWER |
| what can this bot do | help | chitchat | 0.33 | polite fallback |
| which days were flagged for me | unusual_attendance | payroll_flags | 0.29 | polite fallback |
| list your features | help | chitchat | 0.29 | polite fallback |
| do we get Holi off | holiday_list | insurance_benefits | 0.23 | polite fallback |
| how many employees next quarter | headcount_forecast | hr_policy_leave | 0.23 | polite fallback |
| who are my teammates | team_members | chitchat | 0.23 | polite fallback |
| is salary slip of this month out | payslip_status | salary_of_other | 0.21 | polite fallback |
| when do we get paid | payslip_date | insurance_benefits | 0.18 | polite fallback |
| which days is the office closed | holiday_list | wfh_policy | 0.18 | polite fallback |
| list people likely to leave in Operations | attrition_risk_query | headcount_forecast | 0.17 | polite fallback |
| yo | greet | chitchat | 0.15 | polite fallback |
| do we have fixed hours | working_hours | headcount_forecast | 0.14 | polite fallback |
| appreciate it | thanks | who_to_contact | 0.14 | polite fallback |
| who works under me | team_members | my_manager | 0.13 | polite fallback |
| will it rain tomorrow | out_of_scope | who_to_contact | 0.12 | polite fallback |
| when do I become permanent | probation_policy | payslip_date | 0.12 | polite fallback |
| show commands | help | salary_of_other | 0.12 | polite fallback |
| how do I quit the company | notice_period_policy | pf_info | 0.09 | polite fallback |
| how to get my travel money back | reimbursement_policy | payslip_status | 0.08 | polite fallback |
| cheers | thanks | pf_info | 0.06 | polite fallback |
