# Attrition risk score: a one-page guide for managers

*CortexHR · baseline model (logistic regression), evaluated on 2,383 past employee records it had not seen · fictional training data*

## What the score is
A **ranking** of employees by how closely their recent HR record (pay against the role midpoint, months since the last raise, engagement survey, manager changes, commute, attendance and leave) resembles people who **left within 12 months** in the past. People are grouped into three bands: **High** (top 10%), **Medium** (next 20%) and **Low** (the other 70%).

## How good it is (tested honestly)
| Band | Share of staff | Really left within 12 months | Share of all leavers |
|---|---|---|---|
| **High** | 10% | **36%** (about 1 in 3) | 25% |
| **Medium** | 20% | 23% | 31% |
| **Low** | 70% | 9% | 44% |
| Everyone | 100% | 15% | 100% |

* People in the High band leave **2.5x** as often as average. High + Medium (30% of staff) contain **56%** of all leavers.
* Pick one leaver and one stayer: the leaver gets the higher score **71 times out of 100** (a coin flip would be 50).

## What it is NOT
* **Not a verdict on a person.** About **64% of people in the High band stayed.** Many leavers (44%) are in the Low band, so *Low does not mean safe*.
* **Not a percentage chance.** The model's raw number is not a probability. Use the band and the real leave rates above.
* **Not a performance rating**, and never a reason for discipline, a pay cut, fewer opportunities or dismissal.
* **Not the whole picture.** It only sees HR-system data. It knows nothing about health, family or career plans.

## How to use it
1. Treat the High band as a list for a **supportive check-in** (a stay conversation), not as a decision.
2. Look at the person's situation and act on what the company controls: an overdue raise, pay below the role midpoint, workload, a recent manager change.
3. **A person makes every decision; the score only supports it.** Record what you decided and why.
4. Keep the list confidential (HR and the direct manager only). Never tell an employee their score.
5. Leave out people who have already resigned (their decision is known). Refresh the scores regularly, for example each quarter, and re-check fairness each time.

*Limits: the test data is mostly historical. On the 383 most recent real employees the ranking is a little weaker (the leaver is ranked higher 68 times out of 100 instead of 71). A later version will add the top three reasons behind each person's band.*
