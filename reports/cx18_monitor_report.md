## CortexHR monitor: 🟡 WATCH
`monitor-1.0` · 2026-11-18T03:30:18+00:00 · notebook 18 (as monitor.py)

* Drift (WATCH): 1 ALERT, 3 WATCH, 4 OK of 8 inputs; ALERT acknowledged, counted as WATCH: Months since the last raise; missing values changed: Last performance rating.
* Twin resumes (OK): largest gap 0 points over 250 comparisons, 0 people between.
* Pay gaps (OK): largest like-for-like gap of the recommendation -0.10 points (1-6 months vs no gap); gender checked.

### 1. Drift of the attrition model's inputs 🟡 WATCH
attrition_dataset: 2,389 rows the model learned from, observed Jan 2021 to Sep 2025 → attrition_scoring_2026: 430 people scored on 30 Sep 2026.

| Input | Share of the model | PSI | Verdict | Missing: then → now | Mean: then → now |
|---|---|---|---|---|---|
| Engagement survey score | 21.7% | 0.063 | 🟢 OK | 22.1% → 17.0% | 3.44 → 3.52 |
| Months since the last raise | 12.2% | 3.835 | 🔴 ALERT (acknowledged) | 0.0% → 0.0% | 10.99 → 5.01 |
| Manager changes in 12 months | 10.3% | 0.001 | 🟢 OK | 0.0% → 0.0% | 0.31 → 0.34 |
| Tenure in months | 9.1% | 0.209 | 🟡 WATCH | 0.0% → 0.0% | 37.78 → 42.98 |
| Work-from-home share (3 months) | 7.1% | 0.106 | 🟡 WATCH | 0.0% → 0.0% | 0.38 → 0.39 |
| Pay against the role midpoint | 6.1% | 0.104 | 🟡 WATCH | 0.0% → 0.0% | 1.03 → 1.01 |
| Last performance rating | 5.1% | 0.008 | 🟢 OK | 7.6% → 22.6% 🟡 | 3.32 → 3.42 |
| Commute in km | 3.5% | 0.017 | 🟢 OK | 2.3% → 0.0% | 12.41 → 11.77 |

**ALERT acknowledged: Months since the last raise.** Owner: Shamshad Ali, model owner · review by 2027-03-31 · evidence: same date last year, PSI 0.012 (holds). Not a change in the workforce. Raises happen in April, and real rows taken on 30 September sit 5 months after them; the 2,000 synthetic history rows in the training data (2021-2025) do not follow that cycle (a median of 10 months, whatever month they were observed). Against the same date last year (30 Sep 2025, 389 real rows) the PSI is below 0.10. Review before the April 2027 raises: train v3 on real rows, or rebuild the history rows' raise dates from the April cycle.

### 2. Twin resumes (resume-rank-1.1) 🟢 OK
25 pairs × 10 jobs = 250 comparisons: largest gap **0** points, 0 pairs with a gap, at most 0 people between.

### 3. Pay recommendation gaps (pay-band-1.0) 🟢 OK
| Compare | People | Model, like for like | Past offers, like for like | Verdict |
|---|---|---|---|---|
| 1-6 months vs no gap | 124 vs 2,549 | -0.10 | -1.61 | 🟢 OK |
| 7-12 months vs no gap | 122 vs 2,549 | -0.01 | -3.21 | 🟢 OK |
| 13-36 months vs no gap | 139 vs 2,549 | +0.04 | -3.81 | 🟢 OK |
| Female vs Male | 1,222 vs 1,652 | +0.04 | -1.23 | 🟢 OK |
| Other vs Male | 60 vs 1,652 | +0.04 | -0.26 | 🟢 OK |

<sub>PSI < 0.1 OK, 0.1–0.25 WATCH, > 0.25 ALERT · missing share change > 10 points WATCH · OK: every pair scores the same for every job. WATCH: gaps up to 1 point and nobody between. ALERT: a bigger gap, or another resume ranks between two twins. · Like-for-like gap of the recommendation, in points of the band midpoint: below 0.5 OK, 0.5 to 1 WATCH, above 1 ALERT (past offers: -1.23 for women).</sub>
