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
"""

__version__ = "0.9.0"
