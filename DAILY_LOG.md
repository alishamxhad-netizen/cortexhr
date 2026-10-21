# Daily Log
One block per working day (template: `docs/templates/DAILY_LOG.md`). Newest at the top.

---
**Date:** Day 3 · Week 1 (CX-03) · *fill in the real date*
**Done today:** Trained honest baselines on one fixed set of stratified 5-fold splits: Dummy 0.500 (= benchmark), logistic regression 0.711 ± 0.021 (benchmark 0.713), depth-4 tree 0.657, random forest 0.709. Added a leakage alarm (> 0.90) and a tripwire test. Saved out-of-fold probabilities for CX-04.
**Doing next:** CX-04, precision/recall at the top 10%, a calibration curve and High / Medium / Low risk bands.
**Blocked by:** nothing
**One thing I learned:** an unlimited decision tree scored 1.00 on its training folds and 0.54 on new rows. A training score measures memory, not prediction.

---
**Date:** Day 2 · Week 1 (CX-02) · *fill in the real date*
**Done today:** Built `build_pipeline()` in `cortexhr/features.py`: raw rows in, 139 model-ready numbers out. Joined attendance and payroll with a point-in-time rule (only months on or before the observation date), added the HR feature `raise_overdue_band`, and wrote 20 tests including the 3-row test. Pipeline + logistic regression = 0.711 CV ROC-AUC (benchmark 0.713).
**Doing next:** CX-03, dummy and logistic-regression baselines behind the pipeline with stratified 5-fold CV.
**Blocked by:** nothing
**One thing I learned:** joining monthly data without a date cutoff leaks: leavers have fewer months on record, so "months of data" alone scored ROC-AUC 0.96.

---
**Date:** Day 1 · Week 1 (CX-01) · *fill in the real date*
**Done today:** Set up Python 3.13, venv, Git and a private `cortexhr` repo. Audited `attrition_dataset`: 21 problems, 6 leakage columns proven (one column alone scores ROC-AUC 0.96-1.00), class balance 14.6%. Wrote the audit report, a cleaning function and 25 tests. Compared with the vault afterwards: 98/98 planted problems found.
**Doing next:** CX-02, a reusable scikit-learn feature pipeline that joins attendance and payroll features (fitted on training folds only).
**Blocked by:** nothing
**One thing I learned:** `df.duplicated()` said 0 duplicates, but there were 6, because each copy had a new `row_id`. An ID column can hide copies.
