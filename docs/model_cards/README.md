# Model cards (CX-20)

One card for every model in CortexHR v1.0.0, written with the kit's [`MODEL_CARD_TEMPLATE.md`](../templates/MODEL_CARD_TEMPLATE.md). Every card has the same 9 parts: **Purpose · Not for · Data · Method · Metrics · Explanations · Fairness · Limits & risks · Version & owner**. A test checks that every model the API serves, and every model in `models/models_info.json`, has a card with all 9 parts.

| Model | Version | Status | What it does | Headline | Card |
|---|---|---|---|---|---|
| Attrition risk | `attrition-v2` | **in use** (HR and Admin only) | 12-month leave risk for the 430 employees, with 3 reasons each | ROC-AUC 0.718 ± 0.021 (benchmark 0.713); about 0.68 on real rows; women −1.8 points like for like (p = 0.02) | [attrition-v2](attrition-v2.md) |
| Attrition baseline | `attrition-v1` | baseline, not served | the yardstick a new attrition version must beat | ROC-AUC 0.712 ± 0.022 | [attrition-v1](attrition-v1.md) |
| Attendance anomalies | `iforest-attendance-1.0` | in use | flags unusual attendance months, with a reason | precision 0.605, recall 1.000 (benchmark 0.403 / 0.593) | [anomaly-attendance](anomaly-attendance.md) |
| Payroll anomalies | `iforest-payroll-1.0` | in use | checks payslips before payment: reason and money at risk | precision 0.493, recall 1.00 (benchmark 0.223 / 0.41) | [anomaly-payroll](anomaly-payroll.md) |
| HR assistant | `chat-intent-1.0` | in use | understands 33 kinds of HR question, answers or refuses safely | test accuracy 0.788; 48 of 48 refusals | [chat-intent](chat-intent.md) |
| Resume screener | `resume-rank-1.1` | in use (HR and Admin only) | scores resumes against a job ad, personal details masked | 48 of 48 top-5 hits, NDCG@5 0.968; twin gap 0.00 | [resume-screener](resume-screener.md) |
| Pay bands | `pay-band-1.0` | in use | low / mid / high offer inside the role's 2026 band | MAE Rs 65,123 (baseline Rs 67,127); gender gap +0.03 | [pay-band](pay-band.md) |
| Headcount forecast | `headcount-flow-1.0` | in use | 6-month headcount and exits with an 80% range | 31 windows: MAE 5.7 (baseline 9.2); lost the official 6-month test (8.9 vs 4.3) | [headcount-forecast](headcount-forecast.md) |
| Attrition without the age stand-in | `attrition-v3` | **challenger, not served** (Final Challenge, own branch) | v2 without overall experience, to test a fairness fix | same accuracy (ROC-AUC 0.725); the gaps stay: not recommended | [attrition-v3](attrition-v3.md) |

**The model I would not release yet, as the manager: attrition risk (`attrition-v2`).** It scores named employees, but it was trained mostly on generated history and reaches only about 0.68 ROC-AUC on real rows. It also carries a drift alert, and it scores women and people aged 35-44 lower than their real leave rates suggest (measured in CX-20). Until it has been checked against real leavers, it should be used for department totals only. In this training release it stays live, because CX-14, CX-17 and CX-19 required it; it runs on fictional data, for HR and Admin only, with a human-review note on every row. The reasons are in [the card](attrition-v2.md#limits--risks).

**Not a model, but part of the release:** the monitor (`monitor-1.0`, CX-18) checks drift and fairness every 6 hours and at every start of the API. Its checks and limits are in [`reports/CX-18_monitoring_report.md`](../../reports/CX-18_monitoring_report.md).
