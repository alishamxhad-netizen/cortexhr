# CX-14 · Reading 10 rows aloud: what was confusing or unfair, and the fix

## The 10 rows, first draft vs final wording

| row | score | band | first draft | final wording |
|---|---|---|---|---|
| AR-0298 | 0.452 | High | Last engagement score (1.80) \| Last performance rating (2.00) \| Hist bonus share 6m (0.00) | Engagement survey score was 1.8 out of 5 (typical 3.6) \| Last performance rating was 2 of 5 (typical 3): check that goals and support are clear \| Works onsite, so few work-from-home days: 2% of days in the last 3 months (typical 38%) |
| AR-0338 | 0.292 | High | Last engagement score (2.30) \| Manager changes 12m (1) \| Hist bonus share 6m (0.00) | Engagement survey score was 2.3 out of 5 (typical 3.6) \| 1 manager change in the last 12 months (typical 0) \| Works onsite, so few work-from-home days: 2% of days in the last 3 months (typical 38%) |
| AR-0118 | 0.242 | High | Last engagement score (2.30) \| Comp ratio (0.62) \| Manager changes 12m (1) | Engagement survey score was 2.3 out of 5 (typical 3.6) \| Paid 38% below the midpoint of the pay band for the role (typical 1% below) \| 1 manager change in the last 12 months (typical 0) |
| AR-0261 | 0.205 | High | Comp ratio (0.76) \| Manager changes 12m (1) \| Last engagement score (3.30) | Paid 24% below the midpoint of the pay band for the role (typical 1% below) \| 1 manager change in the last 12 months (typical 0) \| Engagement survey score was 3.3 out of 5 (typical 3.6) |
| AR-0278 | 0.204 | Medium | Manager changes 12m (1) \| Last engagement score (2.90) \| Hist lop days 3m (1.50) | 1 manager change in the last 12 months (typical 0) \| Engagement survey score was 2.9 out of 5 (typical 3.6) \| Attendance or leave changed recently: details stay private; ask with care, there can be health or family reasons |
| AR-0385 | 0.164 | Medium | Manager changes 12m (1) \| Last engagement score (nan) \| Hist bonus share 6m (0.00) | 1 manager change in the last 12 months (typical 0) \| No engagement survey answer on record (answering is voluntary) \| Bonus in the last 6 months was 0% of fixed pay (typical 4%) |
| AR-0371 | 0.14 | Medium | Hist bonus share 6m (0.00) \| Last engagement score (3.60) \| Tenure months (6.00) | On a fixed-term contract: more people on this contract type left in past data \| Bonus in the last 6 months was 0% of fixed pay (typical 4%) \| Engagement survey score was 3.6 out of 5 (close to the typical 3.6) |
| AR-0386 | 0.138 | Low | Hist bonus share 6m (0.00) \| Last engagement score (nan) \| Hist lop days 3m (4.00) | Bonus in the last 6 months was 0% of fixed pay (typical 4%) \| No engagement survey answer on record (answering is voluntary) \| Attendance or leave changed recently: details stay private; ask with care, there can be health or family reasons |
| AR-0007 | 0.074 | Low | Comp ratio (0.80) \| Last engagement score (3.30) \| Total experience years (15.80) | Paid 20% below the midpoint of the pay band for the role (typical 1% below) \| Engagement survey score was 3.3 out of 5 (typical 3.6) \| Small effect: Career stage (years of experience): a pattern in past data, never a reason to treat anyone differently |
| AR-0130 | 0.021 | Low | Last raise pct (15.90) \| Training hours 12m (22.30) \| Unpaid leave days 6m (2.00) | Small effect: More people left the Bengaluru office in past data: a pattern about the location \| No other factor raises this score noticeably \| No other factor raises this score noticeably |

## Problems heard, with a real example of each

| problem heard | example row | first draft | final wording | fix |
|---|---|---|---|---|
| Model jargon and raw fractions | AR-0118 | Comp ratio (0.62) | Paid 38% below the midpoint of the pay band for the role (typical 1% below) | plain words, units, and the typical value |
| A number with no comparison: is 1 a lot? | AR-0338 | Manager changes 12m (1) | 1 manager change in the last 12 months (typical 0) | '(typical 0)' next to the person's value |
| Missing values shown as 'nan' | AR-0385 | Last engagement score (nan) | No engagement survey answer on record (answering is voluntary) | says what is missing, and that answering the survey is voluntary |
| Sensitive numbers (leave, absence, loss of pay) on a list a manager may see | AR-0278 | Hist lop days 3m (1.50) | Attendance or leave changed recently: details stay private; ask with care, there can be health or family reasons | no numbers, a care note |
| 'Months since promotion' for someone never promoted: it is really their tenure | AR-0237 | Months since last promotion (31.00) | With the company for 2.6 years: people with less time here left more often in past data, so check support and growth | one driver with tenure: 'Joined N months ago ...' or 'With the company for N years ...' |
| Tenure as if it were the person's fault | AR-0155 | Tenure months (46.00) | Small effect: With the company for 3.8 years: people with less time here left more often in past data, so check support and growth | framed as support and growth the company can check |
| A one-hot column instead of a reason | AR-0011 | Work mode onsite (1) | Works onsite, so few work-from-home days: 6% of days in the last 3 months (typical 38%) | one driver-level sentence |
| Experience stands in for age | AR-0007 | Total experience years (15.80) | Small effect: Career stage (years of experience): a pattern in past data, never a reason to treat anyone differently | 'Career stage ... never a reason to treat anyone differently', no number |
| A weak driver read out like a strong one | AR-0028 | Training hours 12m (11.40) | Small effect: Training in the last 12 months: 11 hours (typical 21) | 'Small effect:', or skipped when also close to typical |

## Checks on all 1,290 reasons

| check | result |
|---|---|
| 430 rows, 3 reasons each, none empty | True |
| no column names, underscores or 'nan' in any reason | True |
| no 'short tenure', 'job hopper', 'old' or 'age' wording | True |
| sensitive drivers never quote a number | True |
| 'Small effect:' reasons | 217 |
| rows with fewer than 3 real reasons ('No other factor ...') | 9 |
| longest reason (characters) | 137 |
