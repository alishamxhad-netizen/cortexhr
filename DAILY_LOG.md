# Daily Log
One block per working day (template: `docs/templates/DAILY_LOG.md`). Newest at the top.

---
**Date:** Day 1 · Week 1 (CX-01) · *fill in the real date*
**Done today:** Set up Python 3.13, venv, Git and a private `cortexhr` repo. Audited `attrition_dataset`: 21 problems, 6 leakage columns proven (one column alone scores ROC-AUC 0.96-1.00), class balance 14.6%. Wrote the audit report, a cleaning function and 25 tests. Compared with the vault afterwards: 98/98 planted problems found.
**Doing next:** CX-02, a reusable scikit-learn feature pipeline that joins attendance and payroll features (fitted on training folds only).
**Blocked by:** nothing
**One thing I learned:** `df.duplicated()` said 0 duplicates, but there were 6, because each copy had a new `row_id`. An ID column can hide copies.
