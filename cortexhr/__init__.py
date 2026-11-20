"""CortexHR: the AI layer of Aura Workforce (fictional training project for Zenith Nova Technologies).

Modules
-------
paths     where the data, reports and figures live (works from any working directory)
audit     reusable data-audit checks used by notebooks/01_data_audit.ipynb (CX-01)
cleaning  clean_attrition() and fix_values(): every CX-01 audit decision as repeatable rules
features  build_pipeline(): raw rows in, model-ready numbers out (CX-02)
evaluation make_cv(), baseline_models(), calibrated_logistic(), CV scores, leakage alarm (CX-03/04)
risk      band_summary(), lift_table(), calibration_table(): honest evaluation tables (CX-04)
anomaly   attendance anomaly detector: IsolationForest + HR rules, ranked review queue (CX-05)
payroll   payroll outlier detector: payslip re-calculation, ratios, rules + IsolationForest (CX-06)
reasons   reason codes, plain sentences, money at risk and the official output format (CX-07)
scoring   build, save and load the detector bundles in models/, score new rows for the API (CX-08)
chat      HR chatbot: text cleaning, TF-IDF intent model, safe replies from hr_faq, save / load (CX-09)
slots     month, leave type, department, job title, period and employee slots; the employee directory (CX-10)
hr_services  the login (demo users), the mock HR service client (X-Demo-User) and CortexHR's AI answers (CX-10)
dialogue  conversations: sessions, follow-ups, clarifying questions, permissions, safe refusals (CX-10)
resumes   resume screener: mask personal details, extract skills and years, rank against a job, explain (CX-11)
fairness  fairness audit: twin gaps, one-detail edits, group gaps, like-for-like gap and shuffle test (CX-12)
attrition attrition v2: LightGBM, nested tuning on the CX-03 folds, paired tests, calibration, versioned models (CX-13)
explain   every person's risk explained: SHAP drivers, plain-English reasons, the sample_attrition_risk format (CX-14)
pay       fair pay bands: 2026-rupee offers, job-related inputs, the career-gap penalty neutralised, low / mid / high (CX-15)
forecast  6-month headcount and exits forecast: hires + exits count models, events, 80% ranges, backtests (CX-16)

monitoring  drift (PSI on the attrition model's 8 most important inputs) and the fairness re-runs: twin resumes and
          pay gaps, OK / WATCH / ALERT, acknowledged alerts; run by monitor.py on a schedule and at API start-up (CX-18)

The CortexHR API (api_skeleton/app) serves all of them behind /v1 and reports this version (CX-17). The Insights
Console (console/, CX-19) is a separate web page on top of that API: it imports nothing from this package.

Release 1.0.0 (CX-20): a model card for every model in docs/model_cards/, RELEASE_NOTES.md, every evaluation re-run
(evaluate_all.py) and the live service checked against this repository (live_check.py).
"""

__version__ = "1.0.0"
