"""CX-13 · Attrition model v2: gradient boosting (LightGBM) on the CX-02 pipeline, tuned and compared honestly.

Honest means:
  * the SAME five folds as CX-03 (evaluation.make_cv), with the feature pipeline re-fitted inside every training fold;
  * tuning (a fixed grid) happens INSIDE each training fold (nested cross-validation), so the score reported for v2
    never comes from a fold that helped choose its settings;
  * the gain over the CX-03 logistic regression is judged fold by fold (paired) and again on 5 fresh splits, with a
    t-test corrected for the overlap between cross-validation training sets (Nadeau & Bengio, 2003);
  * the probabilities are checked against real leave rates and calibrated (sigmoid) inside the training folds.

`python -m cortexhr.attrition` rebuilds models/attrition_v1.joblib, attrition_v2.joblib and attrition_v3.joblib (about 1 minute).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import platform
import warnings
from dataclasses import dataclass
from datetime import datetime, timezone
from math import sqrt
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from scipy import stats
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline

from .evaluation import SEED, calibrated_logistic, make_cv
from .features import TARGET, build_pipeline, load_training_data, output_feature_names
from .paths import DATA_DIR, ROOT

try:                                     # LightGBM is in requirements.txt; the import is guarded so the rest of the
    import lightgbm                      # package (and its tests) still loads where it is missing
    from lightgbm import LGBMClassifier
except ImportError:                      # pragma: no cover
    lightgbm = LGBMClassifier = None

MODEL_VERSION = "attrition-v2"
MODELS_DIR = ROOT / "models"

# Settings that stay fixed: a slow learning rate, and every tree sees 80% of the rows and 50% of the columns
# (randomness that stops single rows or columns from dominating). n_jobs=1 keeps results identical run to run.
FIXED_PARAMS = dict(learning_rate=0.02, subsample=0.8, subsample_freq=1, colsample_bytree=0.5,
                    random_state=SEED, n_jobs=1, verbose=-1)
# The grid that is tuned. num_leaves=2 is a "stump": one question per tree, so the model adds up one-feature effects.
GRID = {"num_leaves": [2, 3, 4, 8], "n_estimators": [150, 300, 800],
        "min_child_samples": [30, 80], "reg_lambda": [0.0, 10.0]}
INNER_SPLITS = 3


def grid_configs(grid: dict | None = None) -> list[dict]:
    grid = grid or GRID
    return [dict(zip(grid, values)) for values in itertools.product(*grid.values())]


def lgbm(params: dict | None = None) -> "LGBMClassifier":
    """A LightGBM classifier with the fixed settings plus `params` (no params = LightGBM's own defaults + seed)."""
    if LGBMClassifier is None:
        raise ImportError("lightgbm is not installed: pip install -r requirements.txt")
    if params is None:
        return LGBMClassifier(random_state=SEED, n_jobs=1, verbose=-1)
    return LGBMClassifier(**FIXED_PARAMS, **params)


def baseline_logistic() -> LogisticRegression:
    """The CX-03 baseline model (the step after the feature pipeline)."""
    return LogisticRegression(class_weight="balanced", max_iter=5000)


# ------------------------------------------------------------------ folds as ready-made matrices
@dataclass
class FoldData:
    """One split, with the feature pipeline fitted on the TRAINING rows only and applied to both parts."""
    X_train: pd.DataFrame
    y_train: np.ndarray
    X_val: pd.DataFrame
    y_val: np.ndarray
    val_index: np.ndarray


def fold_data(X: pd.DataFrame, y: pd.Series, cv=None) -> list[FoldData]:
    """Fit build_pipeline() once per split (instead of once per model), so a grid of models can share it.
    Exactly what Pipeline([features, model]) does inside cross-validation, just cached."""
    out = []
    for train_idx, val_idx in (cv or make_cv()).split(X, y):
        pipe = build_pipeline().fit(X.iloc[train_idx], y.iloc[train_idx])
        out.append(FoldData(pipe.transform(X.iloc[train_idx]), y.iloc[train_idx].to_numpy(),
                            pipe.transform(X.iloc[val_idx]), y.iloc[val_idx].to_numpy(), val_idx))
    return out


def fit_predict(model, fold: FoldData) -> tuple[np.ndarray, float]:
    """Fit on the fold's training part; return P(leave) for its validation rows and the TRAINING ROC-AUC."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")                      # LightGBM's "X does not have valid feature names"
        model.fit(fold.X_train, fold.y_train)
        p_val = model.predict_proba(fold.X_val)[:, 1]
        train_auc = roc_auc_score(fold.y_train, model.predict_proba(fold.X_train)[:, 1])
    return p_val, float(train_auc)


def fold_scores(make_model, folds: list[FoldData]) -> dict:
    """ROC-AUC on every validation fold, the training ROC-AUC, and out-of-fold P(leave) for every row."""
    aucs, train, oof = [], [], np.zeros(sum(len(f.val_index) for f in folds))
    for f in folds:
        p, t = fit_predict(make_model(), f)
        oof[f.val_index] = p
        aucs.append(float(roc_auc_score(f.y_val, p)))
        train.append(t)
    return {"fold_auc": aucs, "roc_auc_mean": float(np.mean(aucs)), "roc_auc_sd": float(np.std(aucs)),
            "train_roc_auc_mean": float(np.mean(train)), "oof": oof}


# ------------------------------------------------------------------ tuning: nested cross-validation
def _config_auc(params: dict, folds: list[FoldData]) -> float:
    return float(np.mean([roc_auc_score(f.y_val, fit_predict(lgbm(params), f)[0]) for f in folds]))


def nested_cv(X: pd.DataFrame, y: pd.Series, configs: list[dict], outer_cv=None,
              inner_splits: int = INNER_SPLITS, n_jobs: int = -1) -> dict:
    """For each outer fold (the CX-03 folds): split its TRAINING rows again (inner folds), score every config
    there, pick the best, refit it on the whole training part and score it on the held-out outer fold.
    The held-out fold never influences the choice, so the outer scores are an honest estimate of
    'LightGBM + this tuning procedure'. Every config is also scored on the outer fold, for the log only."""
    from joblib import Parallel, delayed

    outer = fold_data(X, y, outer_cv or make_cv())
    log, chosen, oof = [], [], np.zeros(len(X))
    for k, f in enumerate(outer, start=1):
        train_rows = np.setdiff1d(np.arange(len(X)), f.val_index)
        inner = fold_data(X.iloc[train_rows].reset_index(drop=True), y.iloc[train_rows].reset_index(drop=True),
                          StratifiedKFold(inner_splits, shuffle=True, random_state=SEED))
        results = Parallel(n_jobs=n_jobs)(delayed(lambda c: (_config_auc(c, inner), _config_auc(c, [f])))(c)
                                          for c in configs)
        best = int(np.argmax([inner_auc for inner_auc, _ in results]))       # chosen on the inner folds ONLY
        for i, (c, (inner_auc, outer_auc)) in enumerate(zip(configs, results)):
            log.append({"outer_fold": k, "config": i, **c, "inner_auc": inner_auc, "outer_auc": outer_auc,
                        "chosen": i == best})
        p, train_auc = fit_predict(lgbm(configs[best]), f)
        oof[f.val_index] = p
        chosen.append({"outer_fold": k, "config": best, **configs[best], "inner_auc": results[best][0],
                       "outer_auc": float(roc_auc_score(f.y_val, p)), "train_auc": train_auc})
    chosen = pd.DataFrame(chosen)
    return {"log": pd.DataFrame(log), "chosen": chosen, "oof": oof,
            "roc_auc_mean": float(chosen["outer_auc"].mean()), "roc_auc_sd": float(chosen["outer_auc"].std(ddof=0))}


def tuning_summary(log: pd.DataFrame) -> pd.DataFrame:
    """One row per config: mean inner AUC (what tuning sees), mean outer AUC (for the log only), times chosen."""
    params = [c for c in GRID if c in log.columns]
    out = (log.groupby(["config", *params])
           .agg(inner_auc=("inner_auc", "mean"), outer_auc=("outer_auc", "mean"), outer_sd=("outer_auc", lambda s: s.std(ddof=0)),
                times_chosen=("chosen", "sum"))
           .reset_index().sort_values("inner_auc", ascending=False))
    return out.round(4)


def choose_final(table: pd.DataFrame, score: str) -> dict:
    """Highest mean ROC-AUC in `table` (one row per config); ties go to the simpler model (fewer leaves, then trees)."""
    best = table.sort_values([score, "num_leaves", "n_estimators"], ascending=[False, True, True]).iloc[0]
    return {k: (float(best[k]) if k == "reg_lambda" else int(best[k])) for k in GRID}


def final_config(X: pd.DataFrame, y: pd.Series, configs: list[dict], cv=None, n_jobs: int = -1) -> tuple[dict, pd.DataFrame]:
    """The settings for the model that is shipped: the same tuning run once on ALL rows (5-fold CV),
    highest mean ROC-AUC; ties go to the simpler model (fewer leaves, then fewer trees)."""
    from joblib import Parallel, delayed

    folds = fold_data(X, y, cv or make_cv())
    aucs = Parallel(n_jobs=n_jobs)(delayed(_config_auc)(c, folds) for c in configs)
    table = pd.DataFrame(configs).assign(cv_auc=np.round(aucs, 4))
    return choose_final(table, "cv_auc"), table.sort_values("cv_auc", ascending=False).reset_index(drop=True)


# ------------------------------------------------------------------ is the gain real?
def corrected_paired_t(diffs, test_share: float) -> dict:
    """Paired t-test on per-fold score differences, corrected for the training sets overlapping
    (Nadeau & Bengio 2003): variance x (1/n + test/train). Without the correction, cross-validation looks far
    more certain than it is."""
    d = np.asarray(diffs, float)
    n = len(d)
    var = d.var(ddof=1) * (1 / n + test_share / (1 - test_share))
    t = d.mean() / sqrt(var) if var > 0 else np.inf
    p = 2 * stats.t.sf(abs(t), df=n - 1)
    return {"folds": n, "mean_gain": round(float(d.mean()), 4), "sd": round(float(d.std(ddof=1)), 4),
            "folds_won": int((d > 0).sum()), "t": round(float(t), 2), "p_value": round(float(p), 3)}


def repeated_comparison(X: pd.DataFrame, y: pd.Series, models: dict, seeds=(1, 2, 3, 4, 5)) -> pd.DataFrame:
    """ROC-AUC of each model on 5 fresh 5-fold splits (seeds never used for tuning): 25 paired comparisons."""
    rows = []
    for seed in seeds:
        for k, f in enumerate(fold_data(X, y, make_cv(seed)), start=1):
            row = {"seed": seed, "fold": k}
            for name, make in models.items():
                row[name] = float(roc_auc_score(f.y_val, fit_predict(make(), f)[0]))
            rows.append(row)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ the models that are saved
VERSIONS = {   # version string -> what it is and what it does today (status corrected in the CX-20 audit)
    "attrition-v1": {"model": "CX-04 balanced logistic regression, calibrated (sigmoid)",
                     "status": "baseline: kept to compare against (CX-13 kept it as champion, v2's gain being within "
                               "noise); the API has never served it",
                     "file": "attrition_v1.joblib"},
    MODEL_VERSION: {"model": "LightGBM tuned in CX-13, calibrated (sigmoid)",
                    "status": "in use: the API's risk list (the CX-14 report), the chat's risk answers and the monitor "
                              "(since CX-14 / CX-17); for HR review only, see docs/model_cards/attrition-v2.md",
                    "file": "attrition_v2.joblib"},
    "attrition-v3": {"model": "attrition-v2 without overall experience (an age stand-in): same settings, calibrated",
                     "status": "challenger (CX-20 Final Challenge): saved and documented, not served; "
                               "see docs/final_challenge.md",
                     "file": "attrition_v3.joblib"},
}
V3_EXCLUDED = ("total_experience_years",)   # tracks age (Spearman 0.73) and adds no accuracy (CX-14): notebook 21


def v2_pipeline(params: dict, calibrate: bool = True, exclude: tuple[str, ...] = ()) -> Pipeline:
    """Raw rows -> CX-02 features -> LightGBM. With calibrate=True the probabilities are re-scaled (Platt / sigmoid)
    on internal folds of the training data, as in CX-04, so a score of 0.30 means about 3 in 10 leave.
    exclude: inputs left out of the features (attrition-v3 leaves out V3_EXCLUDED)."""
    model = CalibratedClassifierCV(lgbm(params), method="sigmoid", cv=5) if calibrate else lgbm(params)
    return Pipeline([("features", build_pipeline(exclude=exclude)), ("model", model)])


def pipeline_for(version: str, params: dict | None = None) -> Pipeline:
    if version == "attrition-v1":
        return calibrated_logistic()
    return v2_pipeline(params, exclude=V3_EXCLUDED if version == "attrition-v3" else ())


def _md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def build_bundle(version: str, params: dict | None = None, X: pd.DataFrame | None = None, y: pd.Series | None = None,
                 evaluation: dict | None = None) -> dict:
    """Fit one version on all training rows and wrap it with everything needed to trust it later:
    version string, settings, the md5 of the training data, library versions and its CX-13 evaluation."""
    if X is None:
        X, y = load_training_data()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pipe = pipeline_for(version, params).fit(X, y)
    libs = {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
            "pandas": pd.__version__, "numpy": np.__version__}
    if version != "attrition-v1":
        libs["lightgbm"] = lightgbm.__version__
    return {
        "model_version": version, **{k: VERSIONS[version][k] for k in ["model", "status"]}, "pipeline": pipe,
        "params": {**FIXED_PARAMS, **params} if params else {"C": 1.0, "class_weight": "balanced", "calibration": "sigmoid, cv=5"},
        "features": output_feature_names(pipe.named_steps["features"]),
        "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "trained_on": {"sheet": "attrition_dataset", "rows": int(len(X)), "leavers": int(y.sum()),
                       "csv_md5": _md5(DATA_DIR / "attrition_dataset.csv"), "target": TARGET},
        "evaluation": evaluation or {}, "library_versions": libs,
        "note": "Support signal for HR review, never a decision. Report the risk band, not the raw number.",
    }


def save_bundle(bundle: dict) -> dict:
    """models/attrition_v1.joblib or attrition_v2.joblib, plus its entry in models/models_info.json."""
    path = MODELS_DIR / VERSIONS[bundle["model_version"]]["file"]
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path, compress=3)
    info_path = MODELS_DIR / "models_info.json"
    info = json.loads(info_path.read_text()) if info_path.exists() else {}
    key = bundle["model_version"].replace("-", "_")                       # attrition_v1 / attrition_v2
    info[key] = {k: bundle[k] for k in ["model_version", "model", "status", "params", "trained_at", "trained_on",
                                        "evaluation", "library_versions"]}
    info[key] |= {"file": path.name, "size_kb": round(path.stat().st_size / 1024)}
    info_path.write_text(json.dumps(info, indent=2) + "\n")
    return info[key]


def load_attrition(version: str = "attrition-v1") -> dict:
    """Load a saved version. A model pickled by another pandas, scikit-learn or LightGBM version may not load at all
    (a pandas 3 pickle fails in pandas 2, the CX-08 lesson) or may behave differently. In that case it is rebuilt from
    the training data with the settings in models_info.json, which any version can read (a few seconds)."""
    current = {"scikit-learn": sklearn.__version__, "pandas": pd.__version__,
               "lightgbm": getattr(lightgbm, "__version__", None)}
    try:
        bundle = joblib.load(MODELS_DIR / VERSIONS[version]["file"])
        saved = bundle["library_versions"]
        reason = next((f"saved with {k} {saved[k]}, running {v}" for k, v in current.items() if k in saved and saved[k] != v), None)
    except Exception as err:                                   # e.g. TypeError from a pandas 3 StringDtype
        reason = f"could not be loaded here ({type(err).__name__})"
    if reason:
        entry = json.loads((MODELS_DIR / "models_info.json").read_text())[version.replace("-", "_")]
        params = {k: entry["params"][k] for k in GRID} if version != "attrition-v1" else None
        bundle = build_bundle(version, params, evaluation=entry.get("evaluation")) | {"rebuilt_on_load": True, "rebuild_reason": reason}
    return bundle


def predict_proba(bundle: dict, rows: pd.DataFrame) -> np.ndarray:
    """P(leave within 12 months) for raw rows shaped like attrition_dataset / attrition_scoring_2026."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return bundle["pipeline"].predict_proba(rows)[:, 1]


if __name__ == "__main__":                                   # python -m cortexhr.attrition
    X_all, y_all = load_training_data()
    best, _ = final_config(X_all, y_all, grid_configs())
    print("v2 settings:", best)
    old = json.loads((MODELS_DIR / "models_info.json").read_text())
    for v, p in [("attrition-v1", None), (MODEL_VERSION, best), ("attrition-v3", best)]:
        evaluation = old.get(v.replace("-", "_"), {}).get("evaluation")          # keep the CX-13 numbers
        print(save_bundle(build_bundle(v, p, X_all, y_all, evaluation))["file"], "saved")
