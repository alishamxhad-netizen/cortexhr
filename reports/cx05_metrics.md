# CX-05 · Attendance anomaly detector: metrics (catch_rate vs unlock_CX-05)

| detector | flagged | real | caught | precision | recall |
|---|---|---|---|---|---|
| A · IsolationForest 3%, kit's raw columns | 221 | 150 | 88 | 0.398 | 0.587 |
| B · IsolationForest 3%, my features | 221 | 150 | 123 | 0.557 | 0.820 |
| C · rules only | 129 | 150 | 121 | 0.938 | 0.807 |
| D · rules OR model (final) | 248 | 150 | 150 | 0.605 | 1.000 |

Benchmark (anomaly_baselines): precision 0.403, recall 0.593, 221 flagged.

## Recall by anomaly type

| anomaly_type | injected | A · IsolationForest 3%, kit's raw columns | B · IsolationForest 3%, my features | C · rules only | D · rules OR model (final) |
|---|---|---|---|---|---|
| IMPOSSIBLE_HOURS | 35 | 3% | 80% | 100% | 100% |
| LATE_SPIKE | 30 | 7% | 33% | 100% | 100% |
| SUDDEN_DROP | 30 | 100% | 100% | 3% | 100% |
| ABSENCE_STREAK | 40 | 100% | 100% | 100% | 100% |
| ZERO_ATTENDANCE | 15 | 100% | 100% | 100% | 100% |

## Review queue (rule hits first, then model score)

| review cap per month | rows reviewed (18 months) | precision | recall |
|---|---|---|---|
| 5 | 90 | 0.911 | 0.547 |
| 10 | 172 | 0.785 | 0.900 |
| 15 | 219 | 0.676 | 0.987 |
