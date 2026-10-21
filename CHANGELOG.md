# Changelog
Release notes for CortexHR. One entry per merged task.

## [0.2.0] · CX-02 Reusable Feature Pipeline
### Added
- `cortexhr/features.py`: `build_pipeline()` (guard → clean → point-in-time history → HR features → ColumnTransformer), `load_training_data()`, `output_feature_names()`, and the column lists (`NUMERIC_FEATURES`, `CATEGORICAL_FEATURES`, `FLAG_FEATURES`, `HISTORY_FEATURES`).
- Point-in-time attendance & payroll summaries (3- and 6-month windows ending at `observation_date`); payroll double payments de-duplicated before summarising.
- HR features: `raise_overdue_band`, `underpaid_and_overdue`, `log_annual_fixed_pay`.
- `notebooks/02_feature_pipeline.ipynb`, `reports/CX-02_feature_pipeline_report.md`, 3-row test evidence.
- `tests/test_features.py`: 20 tests (45 in total).

### Changed
- `cleaning.py`: row-level fixes extracted into `fix_values()` (shared by `clean_attrition()` and the pipeline); salary-typo check uses role midpoints learned with `learn_role_midpoints()`. CX-01 outputs unchanged.
- `notebooks/02_baselines.ipynb` renamed to `03_baselines.ipynb` so notebook numbers follow task order.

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
