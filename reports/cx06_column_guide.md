# CX-06 · payroll_monthly_features: what each column means

| column | meaning (data dictionary) | what I check / how I use it |
|---|---|---|
| payroll_item_id | Unique id of one employee-month pay calculation. | ID of the payslip. Never a model input (an ID says nothing about pay). |
| run_id | Payroll run id (PR-YYYY-MM). | The monthly payroll run (PR-YYYY-MM). Context only. |
| employee_id | Unique employee code (EMP-0001 ...). Same code in every table and every workbook. | Who is paid. Used to find a 2nd payslip in the same month and the person's usual pay. |
| month | Month (first day). | Pay month. Gives the days in the month for pro-rating. |
| department_id | Department code (D00 Executive ... D10 Legal & Compliance). | Context. Not a model input. |
| role_id | Job role code from the roles table. | Context. Not a model input (a role check is a possible extra, see the report). |
| job_level | Level 1 to 7 (1 Associate ... 6 Head, 7 CEO). | Context. Not a model input. |
| overtime_eligible | Y if the role earns overtime pay (levels 1-2 in Support, HR, Finance, Operations). | Y for levels 1-2 in Support, HR, Finance, Operations. Checked: no N row has overtime. |
| monthly_fixed_gross | Full-month fixed gross entitlement (INR). | INPUT. Full-month fixed salary. Compared with the person's usual fixed pay. |
| payable_days | Days paid = days employed minus loss-of-pay days. | INPUT. Days paid. Fixed pay earned = fixed x payable_days / days in month. |
| lop_days | Loss-of-pay days (unpaid absence, unpaid leave, half day = 0.5). | INPUT. Unpaid days (already taken out of payable_days). |
| overtime_hours_paid | Overtime hours paid (capped at 50). | INPUT. Overtime hours; company cap 50 a month. |
| overtime_pay | Overtime pay (2x hourly rate). | CALCULATED. Should be 2 x hourly rate x hours, hourly rate = fixed / (26 days x 8 h). |
| variable_pay | Bonus, incentive or award paid in the month. | INPUT. Bonus, incentive or award. Makes gross > fixed in a legitimate way. |
| variable_pay_type | Performance Bonus, Sales Incentive, Festival Bonus or Spot Award. | Why variable pay was paid. Empty when there is none. |
| gross_pay | Earned fixed pay + overtime + variable pay. | CALCULATED. Should be fixed pay earned + overtime_pay + variable_pay. |
| pf_employee | Employee provident fund deduction. | CALCULATED. 4.8% of fixed pay earned (12% of a 40% basic), max Rs 1,800. 37 people never pay PF. |
| esi_employee | Employee ESI deduction. | CALCULATED. 0.75% of gross for low salaries (fixed up to Rs 21,000). |
| professional_tax | Professional tax deduction. | CALCULATED. Rs 200, or 0 when gross is below Rs 25,000 (a tax slab, not an error). |
| tds | Income tax deducted at source. | CALCULATED. Income tax deducted at source. Can never be more than gross. |
| other_deductions | Other deductions (loan recovery). | INPUT. Loan recovery. |
| total_deductions | Sum of all employee deductions. | CALCULATED. Should be PF + ESI + PT + TDS + other. |
| net_pay | Take-home pay = gross pay minus total deductions. | CALCULATED. Should be gross_pay - total_deductions, and above 0. |

## Ratio features

| ratio | what it means |
|---|---|
| gross_vs_earned | gross pay / fixed pay for the days paid. About 1; higher in bonus or overtime months, 0 if nothing paid |
| gross_miss | how far gross is from the re-calculated gross (fixed for the days paid + overtime + variable), as a share; 0 when it adds up |
| ded_ratio | total deductions / gross pay. Usually 0-0.3; above 1 means deductions are bigger than pay |
| net_ratio | net pay / gross pay (take-home share). Usually 0.7-1; below 0 means negative pay |
| net_miss | how far net is from gross minus deductions (and deductions from the sum of their parts), as a share of gross; 0 when it adds up |
| fixed_vs_own | monthly fixed gross / this employee's usual (median) fixed gross. About 1; raises move it by 5-30% |
| pf_drop | how much lower PF is than expected for the days paid (0 = as expected, 1 = missing); 0 for people who never pay PF |
| overtime_hours_paid | overtime hours paid this month (company cap: 50) |
| ot_pay_miss | how far overtime pay is from 2 x hourly rate x hours, as a share; 0 when it adds up or there is no overtime |
