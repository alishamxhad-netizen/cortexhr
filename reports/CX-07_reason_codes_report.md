# CX-07 · Explain Every Flag: Reason Codes and Money at Risk

| | |
|---|---|
| **Task** | CX-07, Week 2 Day 7 · Module M2 Attendance & Payroll Intelligence |
| **Code** | [`cortexhr/reasons.py`](../cortexhr/reasons.py): sentences, money at risk, signal → reason mapping, ranking, official table |
| **Notebook** | [`notebooks/07_reason_codes.ipynb`](../notebooks/07_reason_codes.ipynb), about 15 seconds |
| **Tests** | [`tests/test_reasons.py`](../tests/test_reasons.py): 22 tests incl. the 20-row test; whole suite 124 passed |
| **Evidence** | [`cx07_top20.md`](cx07_top20.md) (output table) · [`cx07_friend_test.md`](cx07_friend_test.md) · [`cx07_reason_catalog.md`](cx07_reason_catalog.md) · [`cx07_money_check.md`](cx07_money_check.md) · [`cx07_flags_official.csv`](cx07_flags_official.csv) (all 451 flags) |

**Result:**
* **Every flag gets three things:** a reason code, one plain sentence with the real numbers and, for payroll, the money at risk in rupees. That covers all 451 flags: 248 attendance (CX-05) and 203 payroll (CX-06).
* **Official format:** the output has **exactly the 12 columns and column types of `sample_anomaly_results`**.
* **Ranking:** flags are ranked by money at risk.

## 1. Output table: top 20 by money at risk (evidence)

| # | Reason | What the system says | Money at risk |
|---|---|---|---|
| 1 | GROSS_ABOVE_NORM | Gross pay of Rs 28,23,641 is 10 times what fixed pay, overtime and bonus add up to (Rs 2,82,364). | Rs 25,41,276 |
| 2 | GROSS_ABOVE_NORM | Gross pay of Rs 24,24,310 is 10 times what fixed pay, overtime and bonus add up to (Rs 2,42,431). | Rs 21,81,879 |
| 3 | GROSS_ABOVE_NORM | Gross pay of Rs 17,75,780 is 10 times what fixed pay, overtime and bonus add up to (Rs 1,77,578). | Rs 15,98,202 |
| 4 | GROSS_ABOVE_NORM | Gross pay of Rs 16,54,890 is 10 times what fixed pay, overtime and bonus add up to (Rs 1,65,489). | Rs 14,89,401 |
| 5 | GROSS_ABOVE_NORM | Gross pay of Rs 12,86,250 is 10 times what fixed pay, overtime and bonus add up to (Rs 1,28,625). | Rs 11,57,625 |
| 6 | GROSS_ABOVE_NORM | Gross pay of Rs 12,19,890 is 10 times what fixed pay, overtime and bonus add up to (Rs 1,21,989). | Rs 10,97,901 |
| 7 | GROSS_ABOVE_NORM | Gross pay of Rs 10,59,070 is 10 times what fixed pay, overtime and bonus add up to (Rs 1,05,907). | Rs 9,53,163 |
| 8 | GROSS_ABOVE_NORM | Gross pay of Rs 9,85,530 is 10 times what fixed pay, overtime and bonus add up to (Rs 98,553). | Rs 8,86,977 |
| 9 | GROSS_ABOVE_NORM | Gross pay of Rs 8,67,330 is 10 times what fixed pay, overtime and bonus add up to (Rs 86,733). | Rs 7,80,597 |
| 10 | NEGATIVE_NET_PAY | Tax deducted (Rs 6,86,445) is more than gross pay (Rs 5,14,201), so take-home pay is minus Rs 1,74,244. | Rs 6,23,132 |
| 11 | GROSS_ABOVE_NORM | Gross pay of Rs 6,25,455 is 10 times what fixed pay, overtime and bonus add up to (Rs 62,546). | Rs 5,62,910 |
| 12 | GROSS_ABOVE_NORM | Gross pay of Rs 5,65,882 is 10 times what fixed pay, overtime and bonus add up to (Rs 56,588). | Rs 5,09,293 |
| 13 | FIXED_PAY_JUMP | Fixed pay of Rs 6,83,082 is 3.1 times this employee's usual Rs 2,20,349. | Rs 4,62,733 |
| 14 | GROSS_ABOVE_NORM | Gross pay of Rs 5,11,800 is 10 times what fixed pay, overtime and bonus add up to (Rs 51,180). | Rs 4,60,620 |
| 15 | STATISTICAL_OUTLIER | A sales incentive of Rs 4,51,937 makes gross pay Rs 7,30,910, 2.6 times fixed pay for the days paid; please confirm it was approved. | Rs 4,51,937 |
| 16-20 | STATISTICAL_OUTLIER | Five more large sales incentives / bonuses, Rs 4.2-4.4 lakh each, *please confirm* | |

The full 20 rows in the official columns are in [`cx07_top20.md`](cx07_top20.md); all 451 are in `cx07_flags_official.csv`.
* The top 20 holds **14 proven errors worth Rs 1.52 crore**.
* It also holds **6 very large incentives to confirm**. Section 4 explains why they appear and how the clerk's screen handles them.

## 2. A reason a clerk understands, for every kind of flag

**The sample's weakest sentences** are *"Unusual combination of pay ratios versus all other payslips"* and *"Attendance pattern differs sharply from peers and own history"*. Both mean "the model said so", which an audit does not accept. I wrote **reasons first** and mapped the model onto them:

| Kind | Reason code | Example sentence |
|---|---|---|
| proven | `DUPLICATE_PAYMENT` | This is a second payslip for EMP-0112 for October 2025, so net pay of Rs 2,72,123 would be paid twice. |
| proven | `NEGATIVE_NET_PAY` | Tax deducted (Rs 6,86,445) is more than gross pay (Rs 5,14,201), so take-home pay is minus Rs 1,74,244. |
| proven | `ZERO_PAY` | Nothing was paid for April 2026 although 29 days are payable at a fixed pay of Rs 2,01,832 a month. |
| proven | `FIXED_PAY_JUMP` | Fixed pay of Rs 6,83,082 is 3.1 times this employee's usual Rs 2,20,349. |
| proven | `GROSS_ABOVE_NORM` | Gross pay of Rs 28,23,641 is 10 times what fixed pay, overtime and bonus add up to (Rs 2,82,364). |
| proven | `GROSS_BELOW_EXPECTED` | Gross pay of Rs 2,32,085 is 12% less than fixed pay for the 31 paid days (Rs 2,63,733), with nothing else to explain it. |
| proven | `OVERTIME_ABOVE_CAP` | 99 overtime hours were paid (Rs 49,282), but the monthly cap is 50 hours. |
| proven | `OVERTIME_PAY_MISMATCH` | Overtime pay of Rs 18,674 for 48 hours should be Rs 14,005 at double the hourly rate. |
| proven | `PF_NOT_DEDUCTED` | No provident fund was deducted, although this employee normally pays Rs 1,800 a month. |
| proven | `NO_ATTENDANCE` | No attendance was recorded in September 2026 and the 21 scheduled days are not covered by paid leave. |
| proven | `IMPOSSIBLE_HOURS` | An average of 15.1 hours a day for every day present in September 2026 is not humanly possible. |
| proven | `FREQUENT_LATE` | Late 13 times in 21 days present in September 2026. |
| proven | `LONG_UNPAID_ABSENCE` | 13 working days in a row were unpaid absence in August 2026. |
| please check | `STATISTICAL_OUTLIER` (extra pay) | A sales incentive of Rs 4,51,937 makes gross pay Rs 7,30,910, 2.6 times fixed pay for the days paid; please confirm it was approved. |
| please check | `STATISTICAL_OUTLIER` (deductions) | Deductions take 39% of gross pay (Rs 17,000 of Rs 43,542), more than this employee's usual 5%; please check the tax deducted. |
| please check | `PATTERN_SHIFT` (hours) | Worked an average of 4.5 hours a day present, against a usual 8.7 for this employee; please check the time records. |
| please check | `PATTERN_SHIFT` (presence) | Present or on paid leave on 55% of scheduled days in April 2025, against a usual 100%; please check the attendance records. |

All 21 sentence kinds are in [`cx07_reason_catalog.md`](cx07_reason_catalog.md).

**Mapping model signals to reasons.**
* For a model-only flag, the code measures how far each feature is from its typical value, in units of the typical spread (a robust z-score).
* The feature furthest from normal picks the sentence. For example, `gross_vs_earned` gives "a sales incentive of Rs X makes gross pay ...".
* So "the forest found this unusual" becomes "this is what is unusual, please check it".

**Rules for every sentence.** These are tested on all 451 sentences:
* one sentence, starting with a capital letter or a number;
* at most 32 words (the longest is 24);
* rupees in Indian format, months spelled out;
* none of these words: model, score, outlier, ratio, anomaly, statistical, nan;
* proven facts always carry a number and never say "please";
* every "please check" sentence says what to check.

## 3. Money at risk (payroll)

Money at risk is the **rupee gap between what was paid and what should have been paid**:

| Reason | How it is estimated | Who would lose it | Flags | Total |
|---|---|---|---|---|
| GROSS_ABOVE_NORM | gross paid − re-calculated gross | company | 15 | Rs 1,49,63,567 |
| FIXED_PAY_JUMP | (fixed − usual fixed) × days paid / days in month | company | 15 | Rs 30,29,990 |
| DUPLICATE_PAYMENT | the whole net pay of the second payslip | company | 15 | Rs 14,12,955 |
| NEGATIVE_NET_PAY | tax deducted above the employee's usual tax rate | employee | 8 | Rs 11,87,248 |
| ZERO_PAY | re-calculated gross less usual deductions (missing take-home) | employee | 5 | Rs 5,11,010 |
| GROSS_BELOW_EXPECTED | re-calculated gross − gross paid | employee | 12 | Rs 1,70,980 |
| OVERTIME_ABOVE_CAP | overtime pay above 50 hours at double rate | company | 8 | Rs 1,55,278 |
| PF_NOT_DEDUCTED | the PF that should have been deducted | PF account / compliance | 15 | Rs 24,924 |
| OVERTIME_PAY_MISMATCH | overtime paid − 2 × hourly rate × hours | company | 7 | Rs 19,785 |
| STATISTICAL_OUTLIER | the amount behind the unusual signal (e.g. the incentive), to verify | to verify | 103 | Rs 1,13,22,211 |

![Money at risk by reason](figures/cx07_money_by_reason.png)

**Checked against the CX-06 answer key** (measuring only; the estimates were written first and not changed). The key stores each changed field's original value, so the true amount is paid minus original:

| Error type | My estimate | True amount | Median error |
|---|---|---|---|
| WRONG_DECIMAL (15) | Rs 1,49,63,567 | Rs 1,49,63,567 | 0% |
| ROLE_MISMATCH (15) | Rs 30,29,990 | Rs 29,38,083 | +3% |
| DOUBLE_PAYMENT (15) | Rs 14,12,955 | Rs 14,12,955 | 0% |
| NEGATIVE_NET (8) | Rs 11,87,248 | Rs 11,30,394 | 0% |
| ZERO_PAY (5) | Rs 5,11,010 | Rs 5,62,118 | −4% (I estimate missing take-home; the key stores missing gross) |
| OVERTIME_SPIKE (15) | Rs 1,75,063 | Rs 3,16,971 | **−61%** |
| STALE_SALARY (12) | Rs 1,70,980 | Rs 1,70,980 | 0% |
| MISSED_DEDUCTION (15) | Rs 24,924 | Rs 26,615 | 0% |
| **All 100** | **Rs 2,14,75,737** | **Rs 2,15,21,684** | **−0.2%** |

**Overtime is deliberately an "at least" figure.**
* It counts only what policy can prove: pay beyond 50 hours at double rate, or pay that does not match the hours.
* The key shows the *hours themselves* were inflated about 8x, and no rule can prove that from one payslip.
* Comparing with the person's usual overtime pay would come closer. I did not switch after seeing the answer key, because that would be tuning on the labels.

## 4. Ranking by money at risk, and what it buys

The official table is sorted by money at risk, with blank (attendance) rows last. On the CX-06 answer key, the share of the real error money found after each review was:

| Review order | After 5 | After 10 | After 20 | After 50 | After 100 |
|---|---|---|---|---|---|
| **by money at risk** (official table) | **42%** | **62%** | 71% | 84% | 96% |
| proven first, each part by money | 42% | 62% | **79%** | **96%** | **100%** |
| proven first, then most unusual (CX-06 order) | 20% | 48% | 68% | 83% | 100% |
| most unusual first (forest score) | 20% | 48% | 68% | 78% | 84% |

![Money found by review order](figures/cx07_money_found_curve.png)

* **When time allows only a few checks, money order clearly wins.** The biggest mistakes are also the most expensive.
* **Pure money order slows down later.** Very large *please confirm* incentives (all legitimate here) take slots ahead of small proven errors.
* **So, on the clerk's screen, show the two lists from CX-06, each ranked by money:** "Fix before payment" (proven) and "Have a look" (`STATISTICAL_OUTLIER` / `PATTERN_SHIFT`). That is one filter on `reason_code` over the same official table.

## 5. Think for yourself: two flags have the same reason. Which comes first?

Money decides first. When it is equal (every missing PF is about Rs 1,800) or absent (attendance), I break ties in this order (`rs.RANK_ORDER`, tested):

1. **More money at risk.**
2. **The bigger hit for the person.** Rs 1,800 is about 4% of a Rs 49,000 salary but 2% of a Rs 89,000 one.
3. **Proven before possible.** A rule hit beats a "please check".
4. **More unusual** (the anomaly score).
5. **The most recent month.** It can still be fixed before the next payroll run.
6. **Record id,** so the same data always gives the same list.

## 6. 20-row test and friend's feedback

**Automated 20-row test** (`test_twenty_row_test`): it checks the top 20 by money and a varied 20 for the friend test.
* Every sentence passes the clerk checks.
* No sentence contains `nan`, `None` or `{}`.
* The top 20 is in money order and all have an amount.
* The friend sample covers all 15 reason codes. **Passes.**

**Friend test:** [`cx07_friend_test.md`](cx07_friend_test.md) holds 20 rows covering every reason code and every kind of "please check" sentence, with columns to tick.

> **Friend's feedback** 
> * Who (role, not name): a friend who studies Statistics
> * Understood without help:20 of 20
> * Rows not understood, and why: He got every Rows
> * Words they asked about: Nothing
> * What I changed afterwards: Nothing

## 7. Honest limits

* **"Usual" values use all months on file** (usual fixed pay, usual PF, usual tax rate). That is fine for a batch audit. A live check (CX-08) must save these per employee and use earlier months only.
* **Overtime money is a lower bound** (see section 3).
* **Some "please check" sentences describe mild differences.** An example is *"7.8 hours a day against a usual 8.5"*. The forest flagged the row for a combination of small changes, and the sentence names the largest one. That is honest, but it will rarely lead to a fix, which is why these flags belong on the "Have a look" list.
* **Attendance flags have no money at risk** (as in the sample). A next step could cross-check them with payroll: an unpaid absence that payroll did not deduct *is* money at risk.

## 8. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| Why not "Unusual combination of pay ratios"? | It means "the model said so". A clerk cannot act on it and an auditor will not accept it. My sentence names the thing (a Rs 4.5 lakh incentive) and what to check. |
| How do you turn a model flag into a reason? | For that row I find the feature furthest from normal, measured in typical spreads, and use that feature's sentence with the real numbers. |
| What is money at risk? | The rupee gap between paid and what should have been paid: the whole net pay for a duplicate, the extra pay for a decimal slip, the missing PF for a missed deduction. |
| How good are the rupee estimates? | Within 0.2% of the true total on the answer key, exact for most types, and on purpose an "at least" figure for overtime. |
| Two flags with the same reason? | More money first, then the bigger share of the person's pay, then proven before possible, then more unusual, then the most recent month. |
