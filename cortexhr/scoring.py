"""CX-08 · Fit once, save, load once, score any row.

A *bundle* is everything one detector needs to score a NEW row exactly as the batch audit would:
the fitted IsolationForest, the feature list, the training rows' scores (to turn a raw score into
0-1), each employee's usual values, what "normal" looks like for every feature (for the reason
sentences), the payslips already on file (to spot a second payment) and the model version.

Build and save:   python -m cortexhr.scoring          (writes models/*.joblib and models/*.json)
Load (API):       bundles = load_bundles()             (once, at start-up)
Score:            score_payroll(rows, bundles["payroll"]) -> official rows
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from cortexhr import anomaly as an
from cortexhr import payroll as pr
from cortexhr import reasons as rs
from cortexhr.paths import DATA_DIR, ROOT, load_sheet

MODELS_DIR = Path(os.environ.get("CORTEXHR_MODELS_DIR", ROOT / "models"))
FILES = {"attendance": "anomaly_attendance_v1.joblib", "payroll": "anomaly_payroll_v1.joblib"}
CATALOG_FILE = "reason_codes_v1.json"
INFO_FILE = "models_info.json"
SOURCE = {"attendance": "attendance_monthly_features", "payroll": "payroll_monthly_features"}
ATTENDANCE_CONTAMINATION = 0.03          # as chosen in CX-05
PAYROLL_CONTAMINATION = pr.BASELINE_CONTAMINATION   # 2.5%, as chosen in CX-06

LOAD_COUNT = 0          # how many times bundles were read from disk (the API test checks it stays 1)


# ------------------------------------------------------------------ build
def _fingerprint(name: str) -> str:
    """md5 of the training CSV (line endings ignored), so a result can be traced to its data."""
    data = (DATA_DIR / f"{name}.csv").read_bytes().replace(b"\r\n", b"\n")
    return hashlib.md5(data).hexdigest()


def _about(kind: str, df: pd.DataFrame, version: str, contamination: float) -> dict:
    return {
        "kind": kind, "model_version": version, "contamination": contamination, "seed": 42,
        "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "trained_on": {"sheet": SOURCE[kind], "rows": int(len(df)), "employees": int(df["employee_id"].nunique()),
                       "first_month": str(df["month"].min())[:10], "last_month": str(df["month"].max())[:10],
                       "csv_md5": _fingerprint(SOURCE[kind])},
        "library_versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                             "pandas": pd.__version__, "numpy": np.__version__, "joblib": joblib.__version__},
    }


def build_attendance_bundle(att: pd.DataFrame) -> dict:
    """Fit the CX-05 detector (same settings, no labels) and keep everything needed to score new rows."""
    feats = an.attendance_features(att)
    forest = an.isolation_forest(ATTENDANCE_CONTAMINATION, 42).fit(feats[an.MODEL_FEATURES])
    return {
        **_about("attendance", att, an.MODEL_VERSION, ATTENDANCE_CONTAMINATION),
        "features": list(an.MODEL_FEATURES), "forest": forest,
        "train_scores": np.sort(-forest.score_samples(feats[an.MODEL_FEATURES])),
        "reference": an.attendance_reference(att),
        "usual": rs.usual_values(feats, rs.ATTENDANCE_USUAL),
        "signal_stats": rs.signal_stats(feats, an.MODEL_FEATURES),
        "thresholds": {"MAX_PLAUSIBLE_HOURS": an.MAX_PLAUSIBLE_HOURS, "MIN_PLAUSIBLE_HOURS": an.MIN_PLAUSIBLE_HOURS,
                       "LONG_STREAK_DAYS": an.LONG_STREAK_DAYS, "FREQUENT_LATE": an.FREQUENT_LATE},
    }


def build_payroll_bundle(pay: pd.DataFrame) -> dict:
    """Fit the CX-06 detector (same settings, no labels) and keep everything needed to score new payslips."""
    feats = pr.payroll_features(pay)
    forest = pr.isolation_forest(PAYROLL_CONTAMINATION, 42).fit(feats[pr.MODEL_FEATURES])
    return {
        **_about("payroll", pay, pr.MODEL_VERSION, PAYROLL_CONTAMINATION),
        "features": list(pr.MODEL_FEATURES), "forest": forest,
        "train_scores": np.sort(-forest.score_samples(feats[pr.MODEL_FEATURES])),
        "reference": pr.employee_reference(pay),
        "known_payslips": pr.known_payslips(pay),
        "usual": rs.payroll_usual(pay),
        "signal_stats": rs.signal_stats(feats, pr.MODEL_FEATURES),
        "thresholds": {"OVERTIME_CAP_HOURS": pr.OVERTIME_CAP_HOURS, "HOURS_PER_MONTH": pr.HOURS_PER_MONTH,
                       "OVERTIME_MULTIPLIER": pr.OVERTIME_MULTIPLIER, "MISMATCH_SHARE": pr.MISMATCH_SHARE,
                       "MISMATCH_RUPEES": pr.MISMATCH_RUPEES, "FIXED_JUMP_HIGH": pr.FIXED_JUMP_HIGH,
                       "PF_SHARE_OF_FIXED": pr.PF_SHARE_OF_FIXED, "PF_MONTHLY_CAP": pr.PF_MONTHLY_CAP},
    }


def reason_catalog() -> dict:
    """The reason-code logic as readable data: every code, its kind, its base text, how money is estimated."""
    attendance = {code: {"kind": "please check" if code == "PATTERN_SHIFT" else "proven", "text": text}
                  for code, text in an.REASONS.items()}
    payroll = {code: {"kind": "please check" if code == "STATISTICAL_OUTLIER" else "proven", "text": text,
                      "money_at_risk": rs.MONEY_RULES[code][0], "who_would_lose_it": rs.MONEY_RULES[code][1]}
               for code, text in pr.REASONS.items()}
    return {"version": "reasons-1.0", "attendance": attendance, "payroll": payroll,
            "rank_order": [{"sort_by": c, "highest_first": d} for c, d in rs.RANK_ORDER],
            "not_flagged_text": rs.NOT_FLAGGED_TEXT,
            "signal_family": rs.SIGNAL_FAMILY}


def save_bundles(models_dir: Path | str = MODELS_DIR) -> dict:
    """Build both bundles from the kit data and write them (plus the reason catalog and an info file)."""
    models_dir = Path(models_dir)
    models_dir.mkdir(parents=True, exist_ok=True)
    bundles = {"attendance": build_attendance_bundle(load_sheet("attendance_monthly_features")),
               "payroll": build_payroll_bundle(load_sheet("payroll_monthly_features"))}
    info = {}
    for kind, bundle in bundles.items():
        path = models_dir / FILES[kind]
        joblib.dump(_to_plain(bundle), path, compress=3)
        info[kind] = {k: bundle[k] for k in ("model_version", "contamination", "seed", "trained_at", "trained_on",
                                             "library_versions")} | {"file": FILES[kind], "size_kb": round(path.stat().st_size / 1024)}
    (models_dir / CATALOG_FILE).write_text(json.dumps(reason_catalog(), indent=2), encoding="utf-8")
    (models_dir / INFO_FILE).write_text(json.dumps(info, indent=2), encoding="utf-8")
    return bundles


# ------------------------------------------------------------------ portable files
# Tables are stored as plain lists, not pandas objects: a pandas object pickled by pandas 3.0 cannot be
# read by pandas 2.2 (and vice versa), while lists of numbers and text can be read by any version.
TABLES = ("reference", "usual", "signal_stats")


def _to_plain(bundle: dict) -> dict:
    plain = dict(bundle)
    for key in TABLES:
        table = bundle[key]
        plain[key] = {"index": [str(i) for i in table.index], "columns": list(table.columns),
                      "data": table.to_numpy(dtype=float).tolist()}
    if "known_payslips" in bundle:
        known = bundle["known_payslips"]
        plain["known_payslips"] = [[str(e), str(m), str(i)] for (e, m), i in known.items()]
    return plain


def _from_plain(plain: dict) -> dict:
    bundle = dict(plain)
    for key in TABLES:
        t = plain[key]
        bundle[key] = pd.DataFrame(t["data"], index=pd.Index(t["index"], name="employee_id" if key != "signal_stats" else None),
                                   columns=t["columns"])
    if "known_payslips" in plain:
        rows = plain["known_payslips"]
        index = pd.MultiIndex.from_tuples([(e, m) for e, m, _ in rows], names=["employee_id", "month"])
        bundle["known_payslips"] = pd.Series([i for _, _, i in rows], index=index, name=pr.KEY)
    return bundle


# ------------------------------------------------------------------ load
def load_bundles(models_dir: Path | str = MODELS_DIR) -> dict:
    """Read both bundles from disk. The API calls this ONCE, at start-up."""
    global LOAD_COUNT
    models_dir = Path(models_dir)
    missing = [f for f in FILES.values() if not (models_dir / f).exists()]
    if missing:
        raise FileNotFoundError(f"Missing model files in {models_dir}: {missing}. Build them with: python -m cortexhr.scoring")
    bundles = {kind: _from_plain(joblib.load(models_dir / name)) for kind, name in FILES.items()}
    LOAD_COUNT += 1
    for b in bundles.values():
        b["loaded_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        b["same_library_versions"] = b["library_versions"]["scikit-learn"] == sklearn.__version__
    return bundles


# ------------------------------------------------------------------ score
def score_attendance(rows: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    """Explain every row (flagged or not) with the saved attendance detector."""
    results = an.apply_detector(rows, bundle["forest"], bundle["features"], bundle["reference"], bundle["train_scores"])
    return rs.explain_attendance(rows, results, bundle=bundle, only_flagged=False)


def score_payroll(rows: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    """Explain every payslip (flagged or not) with the saved payroll detector."""
    results = pr.apply_detector(rows, bundle["forest"], bundle["features"], bundle["reference"],
                                bundle["train_scores"], bundle["known_payslips"])
    return rs.explain_payroll(rows, results, bundle=bundle, only_flagged=False)


def to_official(explained: pd.DataFrame, scored_at: str | None = None) -> list[dict]:
    """Official sample_anomaly_results rows as plain dicts (JSON-ready: NaN -> None), ranked."""
    scored_at = scored_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    table = rs.official_table(explained, scored_at)
    table = table.astype(object).where(table.notna(), None)
    return table.to_dict(orient="records")


if __name__ == "__main__":
    built = save_bundles()
    for kind, b in built.items():
        print(f"saved {FILES[kind]}: {b['model_version']}, trained on {b['trained_on']['rows']} rows "
              f"({b['trained_on']['first_month']} to {b['trained_on']['last_month']})")
    print(f"saved {CATALOG_FILE} and {INFO_FILE} in {MODELS_DIR}")
