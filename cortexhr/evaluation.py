"""CX-03 · Honest baselines: one set of folds, one way of scoring, for every model.

Every model here is a full Pipeline (features + model), so the feature pipeline is re-fitted on the
training folds only, inside each split. Nothing about a validation fold is known while training.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, make_scorer, precision_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

from .features import build_pipeline

SEED = 42
N_SPLITS = 5
LEAKAGE_ALARM_AUC = 0.90      # an honest model on this data scores about 0.70-0.75

# Scores (probabilities) are judged by ROC-AUC and PR-AUC; yes/no predictions (threshold 0.5) by the rest.
SCORING = {
    "roc_auc": "roc_auc",
    "pr_auc": "average_precision",
    "precision": make_scorer(precision_score, zero_division=0),
    "recall": "recall",
    "f1": make_scorer(f1_score, zero_division=0),
    "accuracy": "accuracy",
}
METRICS = list(SCORING)


def make_cv(seed: int = SEED) -> StratifiedKFold:
    """THE folds. Stratified (each fold keeps ~14.6% leavers), shuffled, fixed seed: same split for every model."""
    return StratifiedKFold(n_splits=N_SPLITS, shuffle=True, random_state=seed)


def fold_table(X: pd.DataFrame, y: pd.Series, cv: StratifiedKFold | None = None) -> pd.DataFrame:
    """Size and leaver share of every validation fold: proof that stratification worked."""
    cv = cv or make_cv()
    rows = []
    for k, (train_idx, val_idx) in enumerate(cv.split(X, y), start=1):
        rows.append({"fold": k, "train_rows": len(train_idx), "validation_rows": len(val_idx),
                     "leavers_in_validation": int(y.iloc[val_idx].sum()),
                     "leaver_share": round(float(y.iloc[val_idx].mean()), 3)})
    return pd.DataFrame(rows)


def fold_ids(X: pd.DataFrame, y: pd.Series, cv: StratifiedKFold | None = None) -> np.ndarray:
    """Fold number (1-5) in which each row is in the VALIDATION part."""
    cv = cv or make_cv()
    out = np.zeros(len(X), dtype=int)
    for k, (_, val_idx) in enumerate(cv.split(X, y), start=1):
        out[val_idx] = k
    return out


# ------------------------------------------------------------------ models
def with_features(model, use_history: bool = True) -> Pipeline:
    """Raw rows -> build_pipeline() -> model, as ONE object (re-fitted per fold by cross-validation)."""
    return Pipeline([("features", build_pipeline(use_history=use_history)), ("model", model)])


def baseline_models(use_history: bool = True) -> dict[str, Pipeline]:
    """The CX-03 models, each matching a row of baseline_benchmarks (plus the 'think for yourself' tree)."""
    return {
        "Dummy (always stays)": with_features(DummyClassifier(strategy="most_frequent"), use_history),
        "Logistic Regression (balanced)": with_features(
            LogisticRegression(class_weight="balanced", max_iter=5000), use_history),
        "Decision Tree (depth 4, balanced)": with_features(
            DecisionTreeClassifier(max_depth=4, class_weight="balanced", random_state=SEED), use_history),
        "Decision Tree (no depth limit)": with_features(
            DecisionTreeClassifier(class_weight="balanced", random_state=SEED), use_history),
        "Random Forest (300 trees, balanced)": with_features(
            RandomForestClassifier(n_estimators=300, class_weight="balanced", n_jobs=-1, random_state=SEED),
            use_history),
    }


def calibrated_logistic(use_history: bool = True) -> Pipeline:
    """CX-04: the same balanced logistic regression, with its probabilities re-scaled (Platt / sigmoid).

    class_weight="balanced" inflates probabilities (average about 0.39 while only 14.6% leave).
    CalibratedClassifierCV learns, on internal folds of the TRAINING data only, how to map the raw
    score to a real-world probability. The ranking (ROC-AUC) stays the same; the numbers become honest.
    """
    model = CalibratedClassifierCV(LogisticRegression(class_weight="balanced", max_iter=5000), method="sigmoid", cv=5)
    return with_features(model, use_history)


def leaky_logistic(use_history: bool = True) -> Pipeline:
    """A deliberately BROKEN model for the alarm demo: the clean pipeline plus one exit column.

    Expects X to carry 'exit_amount_leak' (fnf_settlement_amount with blanks as 0). Never use it for real.
    """
    combine = ColumnTransformer(
        [("clean", build_pipeline(use_history=use_history), slice(None)),
         ("leak", "passthrough", ["exit_amount_leak"])],
        verbose_feature_names_out=False,
    )
    return Pipeline([("features", combine), ("model", LogisticRegression(class_weight="balanced", max_iter=5000))])


# ------------------------------------------------------------------ scoring
def cross_validated_scores(model, X: pd.DataFrame, y: pd.Series, cv: StratifiedKFold | None = None) -> dict:
    """Mean and standard deviation over the 5 validation folds for every metric, plus the TRAINING ROC-AUC.

    The training score is the model judged on the rows it learned from; a big gap to the validation
    score means it memorised instead of learning (overfitting).
    """
    res = cross_validate(model, X, y, cv=cv or make_cv(), scoring=SCORING, return_train_score=True, n_jobs=None)
    out = {}
    for m in METRICS:
        out[f"{m}_mean"] = float(np.mean(res[f"test_{m}"]))
        out[f"{m}_sd"] = float(np.std(res[f"test_{m}"]))
    out["train_roc_auc_mean"] = float(np.mean(res["train_roc_auc"]))
    out["fit_seconds"] = float(np.sum(res["fit_time"]))
    return out


def out_of_fold_proba(model, X: pd.DataFrame, y: pd.Series, cv: StratifiedKFold | None = None) -> np.ndarray:
    """P(leave) for EVERY row, each predicted by the model trained on the other 4 folds (cross_val_predict)."""
    return cross_val_predict(model, X, y, cv=cv or make_cv(), method="predict_proba")[:, 1]


def leakage_alarm(roc_auc: float, threshold: float = LEAKAGE_ALARM_AUC) -> str:
    """Honest attrition models score ~0.70-0.75 here. Anything above 0.90 means: go back to CX-01."""
    return "ALARM: too good to be true, hunt for leakage" if roc_auc > threshold else "ok"


def evaluate(models: dict, X: pd.DataFrame, y: pd.Series, cv: StratifiedKFold | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run every model on the SAME folds. Returns (score table, out-of-fold probabilities per model)."""
    cv = cv or make_cv()
    rows, oof = [], {}
    for name, model in models.items():
        scores = cross_validated_scores(model, X, y, cv)
        scores["leakage_check"] = leakage_alarm(scores["roc_auc_mean"])
        rows.append({"model": name, **scores})
        oof[name] = out_of_fold_proba(model, X, y, cv)
    return pd.DataFrame(rows), pd.DataFrame(oof, index=X.index)


def compare_with_benchmark(results: pd.DataFrame, benchmark: pd.DataFrame, pairs: dict[str, str]) -> pd.DataFrame:
    """Side-by-side table: my mean ± sd vs the benchmark row, and the gap in benchmark standard deviations."""
    bench = benchmark.set_index("model")
    mine = results.set_index("model")
    rows = []
    for my_name, bench_name in pairs.items():
        b, m = bench.loc[bench_name], mine.loc[my_name]
        gap = m["roc_auc_mean"] - b["roc_auc_mean"]
        spread = max(b["roc_auc_sd"], m["roc_auc_sd"], 1e-9)
        rows.append({
            "model": my_name,
            "my_roc_auc": round(m["roc_auc_mean"], 3), "my_sd": round(m["roc_auc_sd"], 3),
            "bench_roc_auc": b["roc_auc_mean"], "bench_sd": b["roc_auc_sd"],
            "gap": round(gap, 3), "gap_in_sd": round(gap / spread, 1) if spread > 1e-6 else 0.0,
            "my_pr_auc": round(m["pr_auc_mean"], 3), "bench_pr_auc": b["pr_auc_mean"],
            "my_recall": round(m["recall_mean"], 3), "bench_recall": b["recall_mean"],
            "my_precision": round(m["precision_mean"], 3), "bench_precision": b["precision_mean"],
            "my_accuracy": round(m["accuracy_mean"], 3), "bench_accuracy": b["accuracy_mean"],
        })
    return pd.DataFrame(rows)
