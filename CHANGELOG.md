# Changelog
Release notes for CortexHR. One entry per merged task.

## [0.1.0] · CX-01 Data Audit & Leakage Hunt
### Added
- `cortexhr/audit.py`: reusable checks (hidden duplicates, range rules, salary-typo cross-check, category variants, one-column cross-validated leakage proof, label-timing check) and column roles (`ID_COLUMNS`, `LEAKAGE_COLUMNS`, `model_input_columns()`).
- `cortexhr/cleaning.py`: `clean_attrition()` (Level-up) and `validate_clean()`.
- `notebooks/01_data_audit.ipynb`: complete audit, with the answer-key comparison added afterwards.
- `reports/`: audit report, 21-row audit table (csv/md/html/png), leakage proof, single-column AUC table, class-balance and missing-value charts.
- `tests/`: 25 pytest tests.
- Project docs: README, setup & Git workflow, daily log, PR description, `.gitignore` (vault and secrets excluded).

### Changed
- `requirements.txt`: lower bounds set to versions verified on Python 3.13 (pandas 2.2+ and 3.x both work).

### Findings that shape later tasks
- 6 leakage columns dropped from all model inputs (`exit_date`, `resignation_date`, `exit_reason`, `exit_interview_done`, `fnf_settlement_amount`, `voluntary_left_within_12m`).
- Class balance 14.6%: stratified CV and imbalance-aware metrics from CX-03 on.
