"""CortexHR: the AI layer of Aura Workforce (fictional training project for Zenith Nova Technologies).

Modules
-------
paths     where the data, reports and figures live (works from any working directory)
audit     reusable data-audit checks used by notebooks/01_data_audit.ipynb (CX-01)
cleaning  clean_attrition() and fix_values(): every CX-01 audit decision as repeatable rules
features  build_pipeline(): raw rows in, model-ready numbers out (CX-02)
evaluation make_cv(), baseline_models(), cross-validated scores, leakage alarm (CX-03)
"""

__version__ = "0.3.0"
