"""CX-15 · Recommend fair pay bands: predict a sensible offer for a role, as a range, and test it for group gaps.

Choices:
  * The target is the offer in 2026 rupees: offered_annual_fixed / market_index (pay inflation, 5.5% a year). An offer
    from 2012 and one from 2026 are then comparable, and 99.3% of offers fall inside their 2026 role band.
  * Features are job-related only: the role's 2026 band midpoint, job level and prior experience.
    Left out on purpose (see EXCLUDED): career gap (a past pay penalty, not a job requirement), skills count (noise,
    says the data dictionary), hire year and source (when or where the row came from), location and education
    (tested: they add nothing, and they can stand in for background), and gender (never available to the model).
  * Past offers carry a career-gap penalty. Leaving the column out stops it being an input, but the penalty still
    lowered the history the model learns from. So the shipped model fits it as a training-only term and sets it to 0
    when predicting (LinearPay(neutralise=...)): everyone is recommended what a hire without the penalty got.
  * The output is a band: low / mid / high = the prediction times the 10th / 90th percentile of the model's own
    out-of-fold error, kept inside the role's 2026 band. A pay recommendation is advice for a person to decide on.
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .evaluation import SEED
from .paths import load_sheet

MODEL_VERSION = "pay-band-1.0"
FEATURES = ["log_band_mid", "job_level", "prior_experience_years"]
EXCLUDED = {
    "career_gap_months": "a past pay penalty on career breaks (the data dictionary calls it a planted bias), not a job requirement",
    "skills_count": "a noise variable (data dictionary)",
    "hire_year / hire_date": "when the offer was made, already handled by the market index",
    "market_index": "used once, to turn every offer into 2026 rupees",
    "source": "where the row came from, not about the job",
    "work_location": "adds nothing (cross-validated MAE 65,307 vs 65,192 without it) and can stand in for where people come from",
    "highest_education": "adds nothing (MAE 65,312) and can stand in for background; the role already sets the requirement",
    "gender": "not in the data; only in the vault, to measure gaps",
}
STATUS = "in use: advice for hiring managers and HR (CX-15)"
BAND_QUANTILES = (0.10, 0.90)          # low / high = 80% of past offers for comparable hires fall inside
NOTE = ("Advice for the hiring manager and HR, who make the final decision. Based on past offers in 2026 rupees, "
        "job-related inputs only; career gaps, gender and background are not used.")


def load_salary() -> pd.DataFrame:
    """salary_training plus the 2026-rupee target and the offer as a share of the role's band midpoint."""
    d = load_sheet("salary_training").copy()
    d["offer_2026"] = d["offered_annual_fixed"] / d["market_index"]
    d["ratio_to_mid"] = d["offer_2026"] / d["band_mid_2026"]
    d["log_band_mid"] = np.log(d["band_mid_2026"])
    d["career_gap_group"] = pd.cut(d["career_gap_months"], [-1, 0, 6, 12, 36],
                                   labels=["no gap", "1-6 months", "7-12 months", "13-36 months"]).astype(str)
    return d


# ------------------------------------------------------------------ the models
class RoleAverage:
    """Baseline: the average past offer for the role (in 2026 rupees, or raw rupees with raw=True)."""
    def __init__(self, raw: bool = False):
        self.raw = raw

    def fit(self, d: pd.DataFrame, y=None):
        target = d["offered_annual_fixed"] if self.raw else d["offer_2026"]
        self.by_role_ = target.groupby(d["role_id"]).mean()
        self.overall_ = float(target.mean())
        return self

    def predict(self, d: pd.DataFrame) -> np.ndarray:
        return d["role_id"].map(self.by_role_).fillna(self.overall_).to_numpy(float)


class BandMidpoint:
    """Reference: the company's own answer, the 2026 band midpoint of the role."""
    def fit(self, d, y=None):
        return self

    def predict(self, d: pd.DataFrame) -> np.ndarray:
        return d["band_mid_2026"].to_numpy(float)


@dataclass
class LinearPay:
    """log(offer) = a + b * log(band midpoint) + c * experience + level effects. On the log scale a coefficient is a
    percentage: c = 0.008 means +0.8% per year of prior experience.
      extra      = more number columns used for fitting AND predicting (to test a column, or to show what copying
                   history looks like);
      categories = more text columns, one-hot like job_level (only to test location and education);
      neutralise = columns used ONLY while fitting, set to 0 when predicting. Fitting with career_gap_months
                   estimates its past penalty, so the penalty cannot hide in the other coefficients; predicting with it
                   at 0 gives everyone the offer a hire WITHOUT the penalty got."""
    extra: list = field(default_factory=list)
    neutralise: list = field(default_factory=list)
    categories: list = field(default_factory=list)

    def _pipe(self):
        num = ["log_band_mid", "prior_experience_years", *self.extra, *self.neutralise]
        return Pipeline([("prep", ColumnTransformer([("num", "passthrough", num),
                                                     ("level", OneHotEncoder(drop="first", handle_unknown="ignore"),
                                                      ["job_level", *self.categories])])),
                         ("model", LinearRegression())])

    def fit(self, d: pd.DataFrame, y=None):
        self.pipe_ = self._pipe().fit(d, np.log(d["offer_2026"]))
        return self

    def predict(self, d: pd.DataFrame) -> np.ndarray:
        if self.neutralise:
            d = d.assign(**{c: 0.0 for c in self.neutralise})
        return np.exp(self.pipe_.predict(d))

    def penalty_removed(self, d: pd.DataFrame) -> np.ndarray:
        """Each past offer with the estimated penalty taken out: what that hire would have been offered without it."""
        coef = self.coefficients()
        return d["offer_2026"].to_numpy(float) * np.exp(-sum(coef[c] * d[c].to_numpy(float) for c in self.neutralise))

    def coefficients(self) -> pd.Series:
        names = self.pipe_.named_steps["prep"].get_feature_names_out()
        return pd.Series(self.pipe_.named_steps["model"].coef_, index=[n.split("__")[-1] for n in names])


@dataclass
class BoostedPay:
    """LightGBM on the same 3 inputs, predicting the offer as a share of the band midpoint (so the trees only have to
    learn the small differences inside a role). Small trees and a slow learning rate (the CX-13 lesson)."""
    params: dict = field(default_factory=lambda: dict(num_leaves=8, n_estimators=300, learning_rate=0.03,
                                                      min_child_samples=30, random_state=SEED, n_jobs=1, verbose=-1))

    def fit(self, d: pd.DataFrame, y=None):
        from lightgbm import LGBMRegressor
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.model_ = LGBMRegressor(**self.params).fit(d[FEATURES], d["ratio_to_mid"])
        return self

    def predict(self, d: pd.DataFrame) -> np.ndarray:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return self.model_.predict(d[FEATURES]) * d["band_mid_2026"].to_numpy(float)


def make_cv(seed: int = SEED) -> KFold:
    return KFold(n_splits=5, shuffle=True, random_state=seed)


def cv_predictions(make_model, d: pd.DataFrame, cv=None) -> np.ndarray:
    """Out-of-fold predictions in 2026 rupees: every row predicted by a model that never saw it."""
    out = np.zeros(len(d))
    for train, val in (cv or make_cv()).split(d):
        out[val] = make_model().fit(d.iloc[train]).predict(d.iloc[val])
    return out


def metrics(d: pd.DataFrame, pred: np.ndarray, fold_of: np.ndarray | None = None) -> dict:
    """MAE and R2 on the 2026-rupee offer, plus R2 INSIDE roles (on the offer / midpoint ratio: how much of the
    difference between people in the same role is explained) and the share of predictions inside the 2026 band."""
    y, mid = d["offer_2026"].to_numpy(float), d["band_mid_2026"].to_numpy(float)
    within = r2_score(d["ratio_to_mid"], pred / mid)
    out = {"MAE (Rs)": float(mean_absolute_error(y, pred)), "MAE as % of band mid": float(np.mean(np.abs(y - pred) / mid)),
           "R2": float(r2_score(y, pred)), "R2 inside a role": float(within),
           "inside the 2026 band": float(np.mean((pred >= d["band_min_2026"]) & (pred <= d["band_max_2026"])))}
    if fold_of is not None:
        per_fold = [mean_absolute_error(y[fold_of == k], pred[fold_of == k]) for k in np.unique(fold_of)]
        out["MAE sd over folds"] = float(np.std(per_fold))
    return out


def fold_ids(d: pd.DataFrame, cv=None) -> np.ndarray:
    ids = np.zeros(len(d), int)
    for k, (_, val) in enumerate((cv or make_cv()).split(d), start=1):
        ids[val] = k
    return ids


# ------------------------------------------------------------------ the band
def band_quantiles(d: pd.DataFrame, oof_pred: np.ndarray, target=None, q=BAND_QUANTILES) -> tuple[float, float]:
    """How far real offers sat from the model's out-of-fold prediction (as a ratio): the 10th and 90th percentile.
    `target` = the offers to compare with (default: the actual offers; the shipped model uses them without the
    career-gap penalty, so a past penalty does not widen the band downwards)."""
    t = d["offer_2026"].to_numpy(float) if target is None else np.asarray(target, float)
    r = t / oof_pred
    return float(np.quantile(r, q[0])), float(np.quantile(r, q[1]))


def bands(pred: np.ndarray, band_min, band_max, q_low: float, q_high: float) -> pd.DataFrame:
    """low / mid / high, each kept inside the role's 2026 band (a recommendation never leaves the company's band)."""
    lo, hi = np.asarray(band_min, float), np.asarray(band_max, float)
    clip = lambda x: np.clip(x, lo, hi)
    return pd.DataFrame({"low": clip(pred * q_low), "mid": clip(pred), "high": clip(pred * q_high)})


def round_to(x, step: int = 5000) -> np.ndarray:
    return (np.round(np.asarray(x, float) / step) * step).astype(int)


@dataclass
class PayBandRecommender:
    """The shipped recommender: LinearPay on job-related inputs, fitted with the career-gap penalty as a training-only
    term (neutralised), and a band width from out-of-fold errors. Saved as plain JSON (no pickle)."""
    neutralise: list = field(default_factory=lambda: ["career_gap_months"])

    def fit(self, d: pd.DataFrame) -> "PayBandRecommender":
        make = lambda: LinearPay(neutralise=list(self.neutralise))
        oof = cv_predictions(make, d)
        self.model_ = make().fit(d)
        target = self.model_.penalty_removed(d) if self.neutralise else d["offer_2026"]
        self.q_low, self.q_high = band_quantiles(d, oof, target)
        oof_band = bands(oof, d["band_min_2026"], d["band_max_2026"], self.q_low, self.q_high)
        target = np.asarray(target, float)
        self.trained_on_ = {"sheet": "salary_training", "rows": len(d),
                            "hire_years": [int(d["hire_year"].min()), int(d["hire_year"].max())]}
        self.evaluation_ = {"cv": "KFold 5, shuffle, seed 42", "oof_mae_rs": round(float(np.mean(np.abs(d["offer_2026"] - oof)))),
                            "comparable_offers_inside_band": round(float(np.mean((target >= oof_band["low"]) & (target <= oof_band["high"]))), 4)}
        coef = self.model_.coefficients()
        self.params_ = {"intercept": float(self.model_.pipe_.named_steps["model"].intercept_),
                        "log_band_mid": float(coef["log_band_mid"]), "prior_experience_years": float(coef["prior_experience_years"]),
                        "job_level": {"1": 0.0, **{c.split("_")[-1]: float(v) for c, v in coef.items() if c.startswith("job_level_")}},
                        "estimated_penalties_removed": {c: float(coef[c]) for c in self.neutralise}}
        roles = d.groupby("role_id")[["department_id", "job_level", "band_min_2026", "band_mid_2026", "band_max_2026"]].first()
        roles["past_hires"] = d.groupby("role_id").size()
        self.roles_ = roles
        return self

    def predict_mid(self, role_id: str, job_level: int, prior_experience_years: float) -> float:
        p, role = self.params_, self.roles_.loc[role_id]
        log_pred = (p["intercept"] + p["log_band_mid"] * np.log(role["band_mid_2026"])
                    + p["prior_experience_years"] * prior_experience_years + p["job_level"].get(str(int(job_level)), 0.0))
        return float(np.exp(log_pred))

    def predict_mids(self, frame: pd.DataFrame) -> np.ndarray:
        """predict_mid() for many hires at once (columns role_id, job_level, prior_experience_years): the same formula
        in the same order. The CX-18 monitor uses it to re-run the CX-15 gap test on every past hire."""
        p = self.params_
        band_mid = self.roles_.loc[frame["role_id"], "band_mid_2026"].to_numpy(float)
        level = np.array([p["job_level"].get(str(int(v)), 0.0) for v in frame["job_level"]], float)
        log_pred = (p["intercept"] + p["log_band_mid"] * np.log(band_mid)
                    + p["prior_experience_years"] * frame["prior_experience_years"].to_numpy(float) + level)
        return np.exp(log_pred)

    def recommend(self, role_id: str, prior_experience_years: float, job_level: int | None = None,
                  market_index: float = 1.0) -> dict:
        """A band for one hire, from job-related inputs only. market_index > 1 for offers after April 2026 (5.5% a year)."""
        if role_id not in self.roles_.index:
            raise KeyError(f"unknown role {role_id!r}: no 2026 band to recommend inside")
        if not 0 <= prior_experience_years <= 45:
            raise ValueError("prior_experience_years must be between 0 and 45")
        role = self.roles_.loc[role_id]
        level = int(job_level or role["job_level"])
        b = bands(np.array([self.predict_mid(role_id, level, prior_experience_years)]), role["band_min_2026"],
                  role["band_max_2026"], self.q_low, self.q_high).iloc[0]
        return {"role_id": role_id, "job_level": level, "prior_experience_years": float(prior_experience_years),
                **{k: int(v) for k, v in zip(["low", "mid", "high"], round_to(b * market_index))},
                "role_band_2026": {"min": int(role["band_min_2026"]), "mid": int(role["band_mid_2026"]), "max": int(role["band_max_2026"])},
                "based_on_past_hires_in_role": int(role["past_hires"]), "model_version": MODEL_VERSION, "note": NOTE}

    def to_dict(self) -> dict:
        return {"model_version": MODEL_VERSION, "status": STATUS, "trained_on": self.trained_on_, "evaluation": self.evaluation_,
                "features": FEATURES, "excluded": EXCLUDED, "params": self.params_,
                "band_quantiles": {"low": self.q_low, "high": self.q_high, "of": list(BAND_QUANTILES)}, "note": NOTE,
                "roles": {r: {k: (v.item() if hasattr(v, "item") else v) for k, v in row.items()} for r, row in self.roles_.iterrows()}}

    @classmethod
    def from_dict(cls, data: dict) -> "PayBandRecommender":
        rec = cls(neutralise=list(data["params"]["estimated_penalties_removed"]))
        rec.params_, rec.q_low, rec.q_high = data["params"], data["band_quantiles"]["low"], data["band_quantiles"]["high"]
        rec.roles_ = pd.DataFrame.from_dict(data["roles"], orient="index")
        rec.trained_on_, rec.evaluation_ = data["trained_on"], data["evaluation"]
        return rec


MODEL_FILE = "pay_band_v1.json"


def save_recommender(rec: PayBandRecommender, models_dir=None) -> str:
    import json
    from .paths import ROOT
    path = (models_dir or ROOT / "models") / MODEL_FILE
    path.write_text(json.dumps(rec.to_dict(), indent=1) + "\n", encoding="utf-8")
    return str(path)


def load_recommender(models_dir=None) -> PayBandRecommender:
    """JSON, so it loads the same on any pandas / scikit-learn version (the CX-08 / CX-13 lesson)."""
    import json
    from .paths import ROOT
    return PayBandRecommender.from_dict(json.loads(((models_dir or ROOT / "models") / MODEL_FILE).read_text(encoding="utf-8")))
