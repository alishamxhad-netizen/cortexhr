"""CX-04 · Honest evaluation tables: risk bands, lift and calibration.

These functions only need the true outcome (y) and a score per person. The scores must be
out-of-fold (cross_val_predict), so no person is judged by a model that trained on them.
The kit's own helpers (cortexhr_helpers.binary_report / risk_bands) are used in the notebook;
this module adds the tables a manager needs to read them.
"""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss

BAND_ORDER = ["High", "Medium", "Low"]


def _arrays(y, scores):
    y = np.asarray(y, dtype=int)
    s = np.asarray(scores, dtype=float)
    if y.shape != s.shape:
        raise ValueError("y and scores must have the same length")
    return y, s


def band_summary(y, scores, bands) -> pd.DataFrame:
    """One row per band (High, Medium, Low) + Total: people, real leavers, leave rate, share of all leavers, lift."""
    y, s = _arrays(y, scores)
    df = pd.DataFrame({"band": np.asarray(bands), "left": y, "score": s})
    base = y.mean()
    rows = []
    for band in BAND_ORDER:
        part = df[df["band"] == band]
        rows.append({
            "band": band,
            "employees": len(part),
            "share_of_employees": len(part) / len(df),
            "real_leavers": int(part["left"].sum()),
            "leave_rate": part["left"].mean() if len(part) else np.nan,
            "share_of_all_leavers": part["left"].sum() / max(y.sum(), 1),
            "lift_vs_average": (part["left"].mean() / base) if len(part) and base > 0 else np.nan,
            "score_min": part["score"].min(), "score_max": part["score"].max(),
        })
    rows.append({"band": "Total", "employees": len(df), "share_of_employees": 1.0, "real_leavers": int(y.sum()),
                 "leave_rate": base, "share_of_all_leavers": 1.0, "lift_vs_average": 1.0,
                 "score_min": s.min(), "score_max": s.max()})
    return pd.DataFrame(rows)


def lift_table(y, scores, n_bins: int = 10) -> pd.DataFrame:
    """Sort people from highest to lowest score and cut into equal groups (deciles by default).

    Group 1 = the highest-scored 10%. 'lift' = leave rate in the group / overall leave rate,
    so 2.0 means the group holds twice as many leavers as a random group of the same size.
    """
    y, s = _arrays(y, scores)
    order = np.argsort(-s, kind="stable")                      # highest score first; ties keep row order
    groups = np.array_split(order, n_bins)
    base, total = y.mean(), y.sum()
    rows, cum_leavers, cum_people = [], 0, 0
    for k, idx in enumerate(groups, start=1):
        leavers = int(y[idx].sum())
        cum_leavers += leavers
        cum_people += len(idx)
        rows.append({
            "group": k, "employees": len(idx), "real_leavers": leavers,
            "random_expected_leavers": round(len(idx) * base, 1),
            "leave_rate": leavers / len(idx), "lift": (leavers / len(idx)) / base if base > 0 else np.nan,
            "cumulative_share_of_employees": cum_people / len(y),
            "cumulative_share_of_leavers": cum_leavers / total if total else np.nan,
        })
    return pd.DataFrame(rows)


def calibration_table(y, scores, n_bins: int = 10) -> pd.DataFrame:
    """Equal-sized score groups: average score vs the share who really left.

    Well calibrated = the two columns match (people scored about 0.30 leave about 3 in 10).
    """
    y, s = _arrays(y, scores)
    order = np.argsort(s, kind="stable")                       # lowest score first
    rows = []
    for k, idx in enumerate(np.array_split(order, n_bins), start=1):
        rows.append({"group": k, "employees": len(idx), "mean_score": s[idx].mean(),
                     "observed_leave_rate": y[idx].mean(),
                     "gap": s[idx].mean() - y[idx].mean()})
    return pd.DataFrame(rows)


def calibration_summary(y, scores) -> dict:
    """Average score vs real leave rate, plus the Brier score (mean squared error of the probabilities; lower is better)."""
    y, s = _arrays(y, scores)
    return {"mean_score": float(s.mean()), "real_leave_rate": float(y.mean()),
            "brier_score": float(brier_score_loss(y, s)),
            "brier_if_everyone_gets_base_rate": float(brier_score_loss(y, np.full_like(s, y.mean())))}


def per_fold_report(report_fn: Callable, y, scores, folds) -> pd.DataFrame:
    """Run a report function (e.g. cortexhr_helpers.binary_report) on each validation fold: mean and sd."""
    y, s = _arrays(y, scores)
    folds = np.asarray(folds)
    rows = [{k: float(v) for k, v in report_fn(y[folds == f], s[folds == f]).items()} for f in np.unique(folds)]
    return pd.DataFrame(rows).agg(["mean", "std"])
