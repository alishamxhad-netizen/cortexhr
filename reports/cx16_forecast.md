# CX-16 · Forecast October 2026 to March 2027 (headcount-flow-1.0, trained through 2026-09)

| forecast_id | metric | department_id | forecast_month | forecast_value | lower_80 | upper_80 |
|---|---|---|---|---|---|---|
| FC-0001 | headcount_end | ALL | 2026-10-01 | 442.80 | 438.00 | 448.00 |
| FC-0002 | headcount_end | ALL | 2026-11-01 | 443.80 | 436.00 | 452.00 |
| FC-0003 | headcount_end | ALL | 2026-12-01 | 445.80 | 435.00 | 457.00 |
| FC-0004 | headcount_end | ALL | 2027-01-01 | 448.20 | 436.00 | 461.00 |
| FC-0005 | headcount_end | ALL | 2027-02-01 | 449.70 | 436.00 | 464.00 |
| FC-0006 | headcount_end | ALL | 2027-03-01 | 449.20 | 434.00 | 465.00 |
| FC-0067 | exits | ALL | 2026-10-01 | 4.80 | 2.00 | 8.00 |
| FC-0068 | exits | ALL | 2026-11-01 | 5.40 | 2.00 | 9.00 |
| FC-0069 | exits | ALL | 2026-12-01 | 5.70 | 3.00 | 9.00 |
| FC-0070 | exits | ALL | 2027-01-01 | 5.80 | 3.00 | 9.00 |
| FC-0071 | exits | ALL | 2027-02-01 | 5.90 | 3.00 | 9.00 |
| FC-0072 | exits | ALL | 2027-03-01 | 6.50 | 3.00 | 10.00 |
| FC-0073 | attrition_rate_monthly_pct | ALL | 2026-10-01 | 1.10 | 0.45 | 1.81 |
| FC-0074 | attrition_rate_monthly_pct | ALL | 2026-11-01 | 1.22 | 0.45 | 2.03 |
| FC-0075 | attrition_rate_monthly_pct | ALL | 2026-12-01 | 1.29 | 0.66 | 2.05 |
| FC-0076 | attrition_rate_monthly_pct | ALL | 2027-01-01 | 1.31 | 0.66 | 2.05 |
| FC-0077 | attrition_rate_monthly_pct | ALL | 2027-02-01 | 1.31 | 0.65 | 2.06 |
| FC-0078 | attrition_rate_monthly_pct | ALL | 2027-03-01 | 1.45 | 0.67 | 2.27 |
| FC-0079 | hires | ALL | 2026-10-01 | 6.60 | 2.00 | 12.00 |
| FC-0080 | hires | ALL | 2026-11-01 | 6.50 | 2.00 | 11.00 |
| FC-0081 | hires | ALL | 2026-12-01 | 7.70 | 3.00 | 13.00 |
| FC-0082 | hires | ALL | 2027-01-01 | 8.30 | 3.00 | 14.00 |
| FC-0083 | hires | ALL | 2027-02-01 | 7.30 | 3.00 | 12.00 |
| FC-0084 | hires | ALL | 2027-03-01 | 6.00 | 2.00 | 11.00 |

## Scenario and references (company headcount)

| month | forecast | 80% range | range width | if a hiring drive runs Jan-Feb 2027 | baseline | kit sample |
|---|---|---|---|---|---|---|
| Oct 2026 | 442.80 | 438-448 | 10.00 | 442.80 | 440.00 | 426.30 |
| Nov 2026 | 443.80 | 436-452 | 16.00 | 443.80 | 441.00 | 429.70 |
| Dec 2026 | 445.80 | 435-457 | 22.00 | 445.80 | 445.00 | 431.40 |
| Jan 2027 | 448.20 | 436-461 | 25.00 | 449.90 | 452.00 | 436.00 |
| Feb 2027 | 449.70 | 436-464 | 28.00 | 452.80 | 456.00 | 439.70 |
| Mar 2027 | 449.20 | 434-465 | 31.00 | 452.20 | 455.00 | 439.80 |

## Departments (headcount_end)

| forecast_month | D01 | D02 | D03 | D04 | D05 | D06 | D07 | D08 | D09 | D10 |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-10-01 | 168.10 | 26.10 | 52.10 | 45.80 | 13.10 | 59.50 | 20.00 | 17.20 | 29.10 | 10.80 |
| 2026-11-01 | 169.10 | 26.10 | 51.60 | 45.80 | 13.10 | 59.80 | 20.00 | 17.30 | 29.40 | 10.70 |
| 2026-12-01 | 170.30 | 26.20 | 51.40 | 46.20 | 12.80 | 60.20 | 20.20 | 17.20 | 29.60 | 10.70 |
| 2027-01-01 | 171.70 | 26.20 | 51.50 | 46.80 | 12.20 | 60.90 | 20.70 | 17.00 | 29.50 | 10.80 |
| 2027-02-01 | 172.40 | 26.20 | 51.60 | 47.30 | 12.10 | 61.40 | 21.30 | 16.80 | 28.70 | 10.70 |
| 2027-03-01 | 172.30 | 26.20 | 51.70 | 47.60 | 12.30 | 61.50 | 21.40 | 16.60 | 27.90 | 10.50 |

## How events are handled

| event | department | term | how it is handled | estimated effect (company model) |
|---|---|---|---|---|
| EV-01 COVID-19 hiring freeze | ALL | freeze | hires: the freeze months (0 hires) left out of the fit; exits: a term for those months | hires: 3 months of 0 hires left out of the hiring fit; exits x0.63 |
| EV-02 Reduced increment cycle | ALL | pay_policy | term in exits for the event month and the next month | exits x0.89 in the event month and the next (80%: 0.64-1.25): no clear effect |
| EV-03 Support scale-up for festive season | D06 | drive | term in hires for the drive months (company: any department's drive; department: its own) | hires x1.19 during company drive months (80%: 0.93-1.54) |
| EV-04 Hybrid work policy introduced | ALL | pay_policy | term in exits for the event month and the next month | exits x0.89 in the event month and the next (80%: 0.64-1.25): no clear effect |
| EV-05 Engineering hiring drive | D01 | drive | term in hires for the drive months (company: any department's drive; department: its own) | hires x1.19 during company drive months (80%: 0.93-1.54) |
| EV-06 Sales expansion hiring drive | D04 | drive | term in hires for the drive months (company: any department's drive; department: its own) | hires x1.19 during company drive months (80%: 0.93-1.54) |
| EV-07 Data & AI team build-out | D03 | drive | term in hires for the drive months (company: any department's drive; department: its own) | hires x1.19 during company drive months (80%: 0.93-1.54) |
| EV-08 New 5-point appraisal framework | ALL | pay_policy | term in exits for the event month and the next month | exits x0.89 in the event month and the next (80%: 0.64-1.25): no clear effect |
| EV-09 Performance bonus paid with April payroll | ALL | pay_policy | term in exits for the event month and the next month | exits x0.89 in the event month and the next (80%: 0.64-1.25): no clear effect |

*A forecast with an 80% range, not a promise: assumes no hiring freeze, hiring drive or pay change in the forecast months. For planning, reviewed by a person.*
