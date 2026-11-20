# CX-20 · Every evaluation re-run (2026-11-19 19:15 UTC)

`python evaluate_all.py --vault <vault>`: every notebook executed from top to bottom in a temporary copy of the repository, then every file it wrote compared with the committed one (line endings, timings and the time of the run left out).

**Result: 109 files rewritten with the same contents, 0 changed, 0 new, 17 charts redrawn, 1 filled-in form kept; 18 of 18 notebooks ran without an error.** Python 3.13.16; vault used.

| Notebook | Time | Files written | Result |
|---|---|---|---|
| `01_data_audit.ipynb` | 7 s | 9 | 6 same, 3 redrawn |
| `02_feature_pipeline.ipynb` | 5 s | 2 | all the same |
| `03_baselines.ipynb` | 45 s | 6 | 4 same, 2 redrawn |
| `04_evaluation_risk_bands.ipynb` | 7 s | 10 | 7 same, 3 redrawn |
| `05_attendance_anomalies.ipynb` | 7 s | 8 | 5 same, 3 redrawn |
| `06_payroll_anomalies.ipynb` | 5 s | 12 | 9 same, 3 redrawn |
| `07_reason_codes.ipynb` | 4 s | 11 | 8 same, 2 redrawn, 1 filled-in |
| `09_hr_chatbot.ipynb` | 25 s | 6 | all the same |
| `10_dialogue.ipynb` | 26 s | 5 | all the same |
| `11_resume_ranking.ipynb` | 6 s | 8 | all the same |
| `12_fairness_audit.ipynb` | 34 s | 10 | all the same |
| `13_attrition_v2.ipynb` | 121 s | 7 | all the same |
| `14_explain_risk.ipynb` | 11 s | 5 | 4 same, 1 redrawn |
| `15_pay_bands.ipynb` | 8 s | 8 | all the same |
| `16_forecast.ipynb` | 24 s | 9 | all the same |
| `18_monitoring.ipynb` | 7 s | 5 | all the same |
| `20_model_cards.ipynb` | 10 s | 3 | all the same |
| `21_final_challenge_attrition_v3.ipynb` | 45 s | 3 | all the same |

## Every file the notebooks wrote

| File | Notebook | Result | First difference |
|---|---|---|---|
| `reports/cx01_audit_table.csv` | 01 | same |  |
| `reports/cx01_audit_table.html` | 01 | same |  |
| `reports/cx01_audit_table.md` | 01 | same |  |
| `reports/cx01_leakage_proof.csv` | 01 | same |  |
| `reports/cx01_single_column_auc.csv` | 01 | same |  |
| `reports/cx01_vault_comparison.csv` | 01 | same |  |
| `reports/figures/cx01_class_balance.png` | 01 | redrawn | 6.8% of pixels differ, same size |
| `reports/figures/cx01_leakage_proof.png` | 01 | redrawn | 10.7% of pixels differ, same size |
| `reports/figures/cx01_missing_values.png` | 01 | redrawn | 13.1% of pixels differ, same size |
| `reports/cx02_three_row_output.csv` | 02 | same |  |
| `reports/cx02_three_row_test.md` | 02 | same |  |
| `reports/cx03_benchmark_comparison.csv` | 03 | same |  |
| `reports/cx03_benchmark_comparison.md` | 03 | same |  |
| `reports/cx03_cv_results.csv` | 03 | same |  |
| `reports/cx03_oof_predictions.csv` | 03 | same |  |
| `reports/figures/cx03_benchmark_comparison.png` | 03 | redrawn | 9.7% of pixels differ, same size |
| `reports/figures/cx03_train_vs_validation.png` | 03 | redrawn | 10.6% of pixels differ, same size |
| `reports/CX-04_manager_note.md` | 04 | same |  |
| `reports/cx04_calibration_table.csv` | 04 | same |  |
| `reports/cx04_lift_table.csv` | 04 | same |  |
| `reports/cx04_metrics_table.csv` | 04 | same |  |
| `reports/cx04_metrics_table.md` | 04 | same |  |
| `reports/cx04_risk_bands.csv` | 04 | same |  |
| `reports/cx04_scores_and_bands.csv` | 04 | same |  |
| `reports/figures/cx04_calibration.png` | 04 | redrawn | 11.0% of pixels differ, same size |
| `reports/figures/cx04_lift.png` | 04 | redrawn | 11.0% of pixels differ, same size |
| `reports/figures/cx04_risk_bands.png` | 04 | redrawn | 9.8% of pixels differ, same size |
| `reports/cx05_attendance_flags.csv` | 05 | same |  |
| `reports/cx05_flags_before_labels.csv` | 05 | same |  |
| `reports/cx05_metrics.csv` | 05 | same |  |
| `reports/cx05_metrics.md` | 05 | same |  |
| `reports/cx05_recall_by_type.csv` | 05 | same |  |
| `reports/figures/cx05_recall_by_type.png` | 05 | redrawn | size 1418x621 -> 1418x619 pixels |
| `reports/figures/cx05_review_curve.png` | 05 | redrawn | 10.1% of pixels differ, same size |
| `reports/figures/cx05_rule_thresholds.png` | 05 | redrawn | 8.6% of pixels differ, same size |
| `reports/cx06_column_guide.csv` | 06 | same |  |
| `reports/cx06_column_guide.md` | 06 | same |  |
| `reports/cx06_flags_before_labels.csv` | 06 | same |  |
| `reports/cx06_metrics.csv` | 06 | same |  |
| `reports/cx06_metrics.md` | 06 | same |  |
| `reports/cx06_payroll_flags.csv` | 06 | same |  |
| `reports/cx06_per_type_results.csv` | 06 | same |  |
| `reports/cx06_rule_examples.csv` | 06 | same |  |
| `reports/cx06_rule_examples.md` | 06 | same |  |
| `reports/figures/cx06_model_score_by_type.png` | 06 | redrawn | 11.0% of pixels differ, same size |
| `reports/figures/cx06_paid_vs_recalculated.png` | 06 | redrawn | 7.5% of pixels differ, same size |
| `reports/figures/cx06_recall_by_type.png` | 06 | redrawn | size 1418x746 -> 1418x744 pixels |
| `reports/cx07_flags_official.csv` | 07 | same |  |
| `reports/cx07_friend_test.csv` | 07 | same |  |
| `reports/cx07_friend_test.md` | 07 | filled-in | the committed copy holds a person's answers |
| `reports/cx07_money_check.csv` | 07 | same |  |
| `reports/cx07_money_check.md` | 07 | same |  |
| `reports/cx07_reason_catalog.csv` | 07 | same |  |
| `reports/cx07_reason_catalog.md` | 07 | same |  |
| `reports/cx07_top20.csv` | 07 | same |  |
| `reports/cx07_top20.md` | 07 | same |  |
| `reports/figures/cx07_money_by_reason.png` | 07 | redrawn | 10.9% of pixels differ, same size |
| `reports/figures/cx07_money_found_curve.png` | 07 | redrawn | 12.5% of pixels differ, same size |
| `reports/cx09_example_conversations.md` | 09 | same |  |
| `reports/cx09_metrics.md` | 09 | same |  |
| `reports/cx09_per_intent.csv` | 09 | same |  |
| `reports/cx09_test_errors.csv` | 09 | same |  |
| `reports/figures/cx09_confusion_matrix.png` | 09 | same |  |
| `reports/figures/cx09_threshold.png` | 09 | same |  |
| `reports/cx10_multi_turn_chats.md` | 10 | same |  |
| `reports/cx10_permissions.md` | 10 | same |  |
| `reports/cx10_refusal_test.csv` | 10 | same |  |
| `reports/cx10_refusal_test.md` | 10 | same |  |
| `reports/cx10_sample_dialogues.md` | 10 | same |  |
| `reports/cx11_misranks.csv` | 11 | same |  |
| `reports/cx11_misranks.md` | 11 | same |  |
| `reports/cx11_misranks_all.csv` | 11 | same |  |
| `reports/cx11_ranking_per_job.csv` | 11 | same |  |
| `reports/cx11_ranking_quality.csv` | 11 | same |  |
| `reports/cx11_ranking_quality.md` | 11 | same |  |
| `reports/cx11_top5_per_job.md` | 11 | same |  |
| `reports/figures/cx11_ranking_quality.png` | 11 | same |  |
| `reports/cx12_before_after.csv` | 12 | same |  |
| `reports/cx12_before_after.md` | 12 | same |  |
| `reports/cx12_fairness_statement.md` | 12 | same |  |
| `reports/cx12_group_gaps.csv` | 12 | same |  |
| `reports/cx12_group_gaps.md` | 12 | same |  |
| `reports/cx12_one_detail_edits.csv` | 12 | same |  |
| `reports/cx12_shortlist_by_group.csv` | 12 | same |  |
| `reports/cx12_twin_gaps.csv` | 12 | same |  |
| `reports/cx12_twin_gaps_before_vault.csv` | 12 | same |  |
| `reports/figures/cx12_before_after.png` | 12 | same |  |
| `reports/cx13_comparison.csv` | 13 | same |  |
| `reports/cx13_comparison.md` | 13 | same |  |
| `reports/cx13_tuning_grid_all_folds.csv` | 13 | same |  |
| `reports/cx13_tuning_log.csv` | 13 | same |  |
| `reports/cx13_tuning_log.md` | 13 | same |  |
| `reports/figures/cx13_tuning.png` | 13 | same |  |
| `reports/figures/cx13_v1_vs_v2.png` | 13 | same |  |
| `reports/cx14_attrition_risk_2026.csv` | 14 | same |  |
| `reports/cx14_drivers.md` | 14 | same |  |
| `reports/cx14_read_aloud.md` | 14 | same |  |
| `reports/cx14_sample_10_rows.md` | 14 | same |  |
| `reports/figures/cx14_shap_summary.png` | 14 | redrawn | 1.3% of pixels differ, same size |
| `reports/cx15_band_examples.md` | 15 | same |  |
| `reports/cx15_gap_table.csv` | 15 | same |  |
| `reports/cx15_gap_table.md` | 15 | same |  |
| `reports/cx15_metrics.csv` | 15 | same |  |
| `reports/cx15_metrics.md` | 15 | same |  |
| `reports/cx15_predictions_before_vault.csv` | 15 | same |  |
| `reports/figures/cx15_gaps.png` | 15 | same |  |
| `models/pay_band_v1.json` | 15 | same |  |
| `reports/cx16_backtest.md` | 16 | same |  |
| `reports/cx16_backtest_holdout.csv` | 16 | same |  |
| `reports/cx16_backtest_summary.csv` | 16 | same |  |
| `reports/cx16_forecast.md` | 16 | same |  |
| `reports/cx16_forecast_2026-10_to_2027-03.csv` | 16 | same |  |
| `reports/figures/cx16_backtest.png` | 16 | same |  |
| `reports/figures/cx16_forecast.png` | 16 | same |  |
| `reports/figures/cx16_history.png` | 16 | same |  |
| `models/forecast_v1.json` | 16 | same |  |
| `reports/cx18_monitor_output.txt` | 18 | same |  |
| `reports/cx18_monitor_report.md` | 18 | same |  |
| `reports/cx18_psi_table.csv` | 18 | same |  |
| `reports/cx18_psi_table.md` | 18 | same |  |
| `reports/figures/cx18_drift.png` | 18 | same |  |
| `reports/cx20_attrition_fairness.csv` | 20 | same |  |
| `reports/cx20_attrition_fairness.md` | 20 | same |  |
| `reports/figures/cx20_attrition_by_age.png` | 20 | same |  |
| `reports/cx20_challenge_attrition_v3.csv` | 21 | same |  |
| `reports/cx20_challenge_attrition_v3.md` | 21 | same |  |
| `reports/figures/cx20_challenge_v2_v3.png` | 21 | same |  |
