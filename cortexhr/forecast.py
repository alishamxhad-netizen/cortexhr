"""CX-16 · Forecast headcount and exits for six months, with an 80% range, tested on the past.

Choices:
  * Headcount is not forecast directly. Every month, headcount_end = headcount_start + hires - exits (true in all 81
    months), so the model forecasts the two flows and adds them up:
      - hires: a count model (negative binomial) with a seasonal shape (2 sine/cosine pairs) and event terms;
      - exits: the same, as a RATE per person (offset = log headcount at the start of the month), so a bigger company
        has more exits without the model needing a trend.
  * No trend in hiring. Hiring rose to 2022-23 and then slowed; a trend fitted on that history kept forecasting growth
    that did not come (rolling backtests: MAE 16.1 with a trend, 5.7 without, 9.6 for the baseline).
  * Recent months count more: each month's weight halves every 36 months (HALF_LIFE), so the hiring level and the exit
    rate follow the last few years rather than 2020. Added after the official 6-month holdout showed the model slow to
    notice change; the half-life was chosen on the earlier windows only (MAE 5.5 vs 5.7, bias -1.2 vs -3.4 people).
  * Workforce events are terms in the model, not ignored and not deleted:
      - the COVID hiring freeze (EV-01) -> its 3 months (0 hires each) are left out of the hiring fit, and a `freeze`
        term in exits; so months of stopped hiring do not drag the normal level down;
      - the 4 department hiring drives (EV-03, -05, -06, -07) -> `drive` in hires, so they do not pass for seasons;
      - pay and policy changes (EV-02, -04, -08, -09) -> `pay_policy` in exits, for the event month and the next one.
    No event is known for the forecast months, so all three are 0 there; `future_events` lets a planner ask "what if".
  * The range comes from simulation: 4,000 paths, each with its own draw of the model's coefficients (parameter
    uncertainty) and its own random hires and exits (month-to-month noise). The 80% range is the 10th-90th percentile.
  * Departments use the same model on their own history (and their own drives); their forecasts are then scaled so
    they add up to the company forecast (minus the 1-person Executive Office, D00, which is kept constant).
  * The baseline is "same as last year plus trend": y(t+k) = y(t) + [y(t+k-12) - y(t-12)], i.e. last year's change in
    the same months, added to today's headcount. Exits: the same-month average of the last 3 years (as sample_forecast).
"""
from __future__ import annotations

import json
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .paths import ROOT, load_sheet

MODEL_VERSION = "headcount-flow-1.0"
MODEL_FILE = "forecast_v1.json"
HORIZON = 6
N_PATHS = 4000
SEED = 16
QUANTILES = (0.10, 0.90)
HARMONICS = 2
HALF_LIFE = 36                                              # months; weight = 0.5 ** (age / HALF_LIFE)
DEPARTMENTS = [f"D{i:02d}" for i in range(1, 11)]          # D00 (1 person, no hires or exits) is kept constant
SAMPLE_COLUMNS = ["forecast_id", "metric", "department_id", "forecast_month", "forecast_value", "lower_80",
                  "upper_80", "method", "trained_through", "model_version"]

FREEZES = ("EV-01",)
HIRING_DRIVES = ("EV-03", "EV-05", "EV-06", "EV-07")
PAY_POLICY = ("EV-02", "EV-04", "EV-08", "EV-09")
EVENT_TERMS = {"hires": ["freeze", "drive"], "exits": ["freeze", "pay_policy"]}
HOW_HANDLED = {
    "freeze": "hires: the freeze months (0 hires) left out of the fit; exits: a term for those months",
    "drive": "term in hires for the drive months (company: any department's drive; department: its own)",
    "pay_policy": "term in exits for the event month and the next month",
}
METHOD = ("hires and exits forecast separately (negative binomial: season + event terms, exits as a rate per person, "
          "recent months weighted more), added up over 4,000 simulated paths")
METHOD_DEPT = METHOD + "; scaled to add up to the company forecast"
BASELINE_METHOD = "same as last year plus trend (headcount); same-month average of last 3 years (exits)"
NOTE = ("A forecast with an 80% range, not a promise: assumes no hiring freeze, hiring drive or pay change in the "
        "forecast months. For planning, reviewed by a person.")


# ------------------------------------------------------------------ data
def load_history() -> pd.DataFrame:
    h = load_sheet("monthly_headcount_history")
    h["month"] = pd.to_datetime(h["month"])
    return h


def load_events() -> pd.DataFrame:
    e = load_sheet("workforce_events")
    for c in ["start_date", "end_date"]:
        e[c] = pd.to_datetime(e[c])
    return e


def series(history: pd.DataFrame, dept: str = "ALL") -> pd.DataFrame:
    """One department's months in order (or the company total, 'ALL')."""
    s = history[history["department_id"] == dept].set_index("month").sort_index()
    return s.asfreq("MS")


def event_months(event: pd.Series) -> pd.DatetimeIndex:
    first = event["start_date"].to_period("M").to_timestamp()
    last = event["end_date"].to_period("M").to_timestamp()
    return pd.date_range(first, last, freq="MS")


def event_terms(months: pd.DatetimeIndex, dept: str = "ALL", events: pd.DataFrame | None = None) -> pd.DataFrame:
    """0/1 columns freeze, drive, pay_policy for these months (see HOW_HANDLED)."""
    events = load_events() if events is None else events
    terms = pd.DataFrame(0.0, index=months, columns=["freeze", "drive", "pay_policy"])
    for _, e in events.iterrows():
        m = event_months(e)
        if e["event_id"] in FREEZES:
            terms.loc[terms.index.isin(m), "freeze"] = 1.0
        elif e["event_id"] in HIRING_DRIVES and dept in ("ALL", e["department_id"]):
            terms.loc[terms.index.isin(m), "drive"] = 1.0
        elif e["event_id"] in PAY_POLICY:
            terms.loc[terms.index.isin(m.union(m + pd.DateOffset(months=1))), "pay_policy"] = 1.0
    return terms


def design(months: pd.DatetimeIndex, kind: str, terms: pd.DataFrame, harmonics: int = HARMONICS) -> pd.DataFrame:
    """Model inputs for one flow: a constant, the seasonal shape (sine/cosine of the month) and the event terms."""
    X = pd.DataFrame({"const": 1.0}, index=months)
    month = months.month.to_numpy()
    for k in range(1, harmonics + 1):
        X[f"sin{k}"] = np.sin(2 * np.pi * k * month / 12)
        X[f"cos{k}"] = np.cos(2 * np.pi * k * month / 12)
    for t in EVENT_TERMS[kind]:
        X[t] = terms[t].to_numpy()
    return X


# ------------------------------------------------------------------ the count models
@dataclass
class CountModel:
    """A fitted count model: coefficients (log scale), their covariance, and the negative binomial dispersion.
    `left_out` = event terms whose months had no events of this kind at all (e.g. 0 hires in all 3 freeze months):
    their months are left out of the fit, which is what a term with an infinitely large effect would do."""
    columns: list
    params: np.ndarray
    cov: np.ndarray
    alpha: float
    alpha_se: float
    family: str
    pvalues: np.ndarray
    bse: np.ndarray
    left_out: dict

    def summary(self) -> pd.DataFrame:
        z = 1.2816                                              # 80% interval on the multiplier, like the forecast
        return pd.DataFrame({"coef": self.params, "multiplier": np.exp(self.params),
                             "low_80": np.exp(self.params - z * self.bse), "high_80": np.exp(self.params + z * self.bse),
                             "p_value": self.pvalues}, index=self.columns)


def fit_counts(y: pd.Series, X: pd.DataFrame, offset: np.ndarray | None = None,
               weights: np.ndarray | None = None) -> CountModel:
    """Negative binomial (counts that vary more than pure chance); Poisson when there is no such extra variation
    (the negative binomial then does not converge). Event terms: a term that never happens in the training months
    is dropped; a term whose months have a count of 0 every time has its months left out (see CountModel).
    weights: how much each month counts. The dispersion is estimated without weights, then the coefficients are
    re-fitted with them (a weighted month carries less information, so the coefficients get wider ranges)."""
    import statsmodels.api as sm
    y = y.astype(float)
    offset = np.zeros(len(y)) if offset is None else np.asarray(offset, float)
    weights = np.ones(len(y)) if weights is None else np.asarray(weights, float)
    rows, left_out = np.ones(len(y), bool), {}
    for c in X.columns:
        if c in ("freeze", "drive", "pay_policy") and X[c].sum() > 0 and y[X[c].to_numpy() == 1].sum() == 0:
            left_out[c] = int(X[c].sum())
            rows &= X[c].to_numpy() == 0
    X, y, offset, weights = X[rows], y[rows].to_numpy(), offset[rows], weights[rows]
    keep = [c for c in X.columns if c == "const" or X[c].std() > 0]
    Xk = X[keep].to_numpy(float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            r = sm.NegativeBinomial(y, Xk, offset=offset).fit(disp=0, maxiter=300)
            p, cov = np.asarray(r.params), np.asarray(r.cov_params())
            if not (r.mle_retvals.get("converged", True) and np.all(np.isfinite(np.diag(cov))) and np.all(np.diag(cov) > 0)):
                raise ValueError("not converged")
            alpha, alpha_se, family = float(max(p[-1], 1e-6)), float(np.sqrt(cov[-1, -1])), "negative binomial"
            fam = sm.families.NegativeBinomial(alpha=alpha)
        except Exception:
            alpha, alpha_se, family, fam = 1e-6, 0.0, "poisson", sm.families.Poisson()
        g = sm.GLM(y, Xk, family=fam, offset=offset, var_weights=weights).fit()
    return CountModel(keep, np.asarray(g.params), np.asarray(g.cov_params()), alpha, alpha_se, family,
                      np.asarray(g.pvalues), np.asarray(g.bse), left_out)


@dataclass
class FlowModel:
    dept: str
    trained_through: pd.Timestamp
    last_headcount: float
    hires: CountModel
    exits: CountModel


def recency_weights(n_months: int, half_life: float | None = HALF_LIFE) -> np.ndarray:
    """1 for the latest month, 0.5 for the month half_life months earlier, and so on. None = all months equal."""
    age = np.arange(n_months)[::-1]
    return np.ones(n_months) if not half_life else 0.5 ** (age / half_life)


def fit_flow(history: pd.DataFrame, dept: str = "ALL", origin=None, events: pd.DataFrame | None = None,
             half_life: float | None = HALF_LIFE) -> FlowModel:
    """Fit hires and exits for one department using only the months up to `origin` (default: all known months)."""
    s = series(history, dept)
    if origin is not None:
        s = s.loc[:pd.Timestamp(origin)]
    terms = event_terms(s.index, dept, events)
    weights = recency_weights(len(s), half_life)
    hires = fit_counts(s["hires"], design(s.index, "hires", terms), weights=weights)
    exits = fit_counts(s["exits"], design(s.index, "exits", terms),
                       offset=np.log(s["headcount_start"].clip(lower=1)).to_numpy(), weights=weights)
    return FlowModel(dept, s.index[-1], float(s["headcount_end"].iloc[-1]), hires, exits)


def future_months(origin, horizon: int = HORIZON) -> pd.DatetimeIndex:
    return pd.date_range(pd.Timestamp(origin) + pd.DateOffset(months=1), periods=horizon, freq="MS")


def simulate(model: FlowModel, horizon: int = HORIZON, n: int = N_PATHS, seed: int = SEED,
             future_events: dict | None = None) -> tuple[pd.DatetimeIndex, dict]:
    """n possible futures. Each path draws its own coefficients (how sure we are about the model) and its own monthly
    hires and exits (how noisy months are); headcount follows the identity end = start + hires - exits.
    future_events, e.g. {"drive": ["2027-01-01", "2027-02-01"]}, switches an event term on for those months."""
    months = future_months(model.trained_through, horizon)
    terms = pd.DataFrame(0.0, index=months, columns=["freeze", "drive", "pay_policy"])
    for term, when in (future_events or {}).items():
        terms.loc[terms.index.isin(pd.to_datetime(when)), term] = 1.0
    rng = np.random.default_rng(seed)

    def draws(cm: CountModel, kind: str):
        X = design(months, kind, terms).reindex(columns=cm.columns, fill_value=0.0).to_numpy()
        beta = rng.multivariate_normal(cm.params, cm.cov, size=n, method="svd")
        alpha = np.clip(rng.normal(cm.alpha, cm.alpha_se, size=n), 1e-6, None)
        return np.exp(beta @ X.T), alpha                           # (n, horizon) expected counts, dispersion per path

    mu_h, a_h = draws(model.hires, "hires")
    rate_e, a_e = draws(model.exits, "exits")
    headcount = np.full(n, model.last_headcount)
    out = {k: np.zeros((n, horizon)) for k in ["hires", "exits", "headcount_end", "attrition_rate_monthly_pct"]}
    for i in range(horizon):
        hires = rng.negative_binomial(1 / a_h, 1 / (1 + a_h * mu_h[:, i]))
        mu_e = rate_e[:, i] * headcount
        exits = np.minimum(rng.negative_binomial(1 / a_e, 1 / (1 + a_e * mu_e)), headcount)
        out["attrition_rate_monthly_pct"][:, i] = exits / np.clip(headcount, 1, None) * 100
        headcount = headcount + hires - exits
        out["hires"][:, i], out["exits"][:, i], out["headcount_end"][:, i] = hires, exits, headcount
    return months, out


def summarise(months: pd.DatetimeIndex, paths: dict, q=QUANTILES) -> pd.DataFrame:
    """One row per month and metric: the mean of the paths and the 80% range."""
    rows = []
    for metric, v in paths.items():
        for i, m in enumerate(months):
            rows.append({"metric": metric, "forecast_month": m, "forecast_value": float(v[:, i].mean()),
                         "lower_80": float(np.quantile(v[:, i], q[0])), "upper_80": float(np.quantile(v[:, i], q[1]))})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ the baseline
def seasonal_baseline(history: pd.DataFrame, dept: str = "ALL", origin=None, horizon: int = HORIZON) -> pd.DataFrame:
    """Same as last year plus trend: today's headcount + last year's change over the same months.
    Exits: the average of the same month in the last 3 years (the sample_forecast method)."""
    s = series(history, dept)
    origin = s.index[-1] if origin is None else pd.Timestamp(origin)
    y = s["headcount_end"]
    months = future_months(origin, horizon)
    year = pd.DateOffset(years=1)
    hc = [y.loc[origin] + y.loc[m - year] - y.loc[origin - year] for m in months]
    ex = [np.mean([s.loc[m - pd.DateOffset(years=j), "exits"] for j in (1, 2, 3)]) for m in months]
    return pd.DataFrame({"headcount_end": np.asarray(hc, float), "exits": ex}, index=months)


def kit_sample_method(history: pd.DataFrame, dept: str = "ALL", origin=None, horizon: int = HORIZON,
                      window: int = 36, strength: float = 0.5) -> pd.Series:
    """The method behind sample_forecast ("linear trend (36m) + half-strength seasonality"), rebuilt: a straight line
    through the last 36 months, plus half of each calendar month's average distance from that line. It reproduces
    the sample's headcount rows exactly. Weakness: the forecast starts on the line, not at today's headcount."""
    y = series(history, dept)["headcount_end"]
    origin = y.index[-1] if origin is None else pd.Timestamp(origin)
    w = y.loc[:origin].iloc[-window:]
    t = np.arange(len(w))
    slope, intercept = np.polyfit(t, w.to_numpy(float), 1)
    seasonal = (w - (intercept + slope * t)).groupby(w.index.month).mean()
    months = future_months(origin, horizon)
    trend = intercept + slope * np.arange(len(w), len(w) + horizon)
    return pd.Series(trend + strength * seasonal.reindex(months.month).to_numpy(), index=months)


# ------------------------------------------------------------------ forecasts for every department
def forecast_all(history: pd.DataFrame, origin=None, n: int = N_PATHS, seed: int = SEED,
                 future_events: dict | None = None, events: pd.DataFrame | None = None):
    """The company forecast plus the 10 departments, reconciled. Returns (summary rows, company paths, fitted models)."""
    company = fit_flow(history, "ALL", origin, events)
    months, paths = simulate(company, n=n, seed=seed, future_events=future_events)
    rows = summarise(months, paths).assign(department_id="ALL")
    models, dept_rows = {"ALL": company}, []
    for i, dept in enumerate(DEPARTMENTS):
        m = fit_flow(history, dept, origin, events)
        models[dept] = m
        _, p = simulate(m, n=n, seed=seed + 1 + i, future_events=None)
        dept_rows.append(summarise(months, {"headcount_end": p["headcount_end"]}).assign(department_id=dept))
    depts = pd.concat(dept_rows, ignore_index=True)
    d00 = float(series(history, "D00").loc[:company.trained_through, "headcount_end"].iloc[-1])
    total = depts.groupby("forecast_month")["forecast_value"].sum()
    target = rows[rows["metric"] == "headcount_end"].set_index("forecast_month")["forecast_value"] - d00
    factor = (target / total).rename("factor")
    depts = depts.join(factor, on="forecast_month")
    for c in ["forecast_value", "lower_80", "upper_80"]:
        depts[c] = depts[c] * depts["factor"]
    return pd.concat([rows, depts.drop(columns="factor")], ignore_index=True), paths, models, factor


def to_sample_format(rows: pd.DataFrame, trained_through) -> pd.DataFrame:
    """The sample_forecast columns: company headcount, the 10 departments, then company exits, attrition rate, hires."""
    order = {"headcount_end": 0, "exits": 2, "attrition_rate_monthly_pct": 3, "hires": 4}
    r = rows.copy()
    r["_o"] = r["metric"].map(order) + (r["department_id"] != "ALL") * 1
    r["_d"] = r["department_id"].map(lambda d: -1 if d == "ALL" else int(d[1:]))
    r = r.sort_values(["_o", "_d", "forecast_month"]).reset_index(drop=True)
    digits = r["metric"].map({"attrition_rate_monthly_pct": 2}).fillna(1).astype(int)
    for c in ["forecast_value", "lower_80", "upper_80"]:
        r[c] = [round(float(v), d) for v, d in zip(r[c], digits)]
    r["forecast_month"] = pd.to_datetime(r["forecast_month"]).dt.strftime("%Y-%m-%d")
    r["method"] = np.where(r["department_id"] == "ALL", METHOD, METHOD_DEPT)
    r["trained_through"] = pd.Timestamp(trained_through).strftime("%Y-%m")
    r["model_version"] = MODEL_VERSION
    r["forecast_id"] = [f"FC-{i:04d}" for i in range(1, len(r) + 1)]
    return r[SAMPLE_COLUMNS]


# ------------------------------------------------------------------ backtests
def backtest(history: pd.DataFrame, origins, dept: str = "ALL", n: int = 1500, seed: int = SEED,
             half_life: float | None = HALF_LIFE, events: pd.DataFrame | None = None) -> pd.DataFrame:
    """For each origin: fit on the months up to it, forecast the next 6, compare with what happened.
    One row per origin, horizon and method (baseline, model), for headcount and exits."""
    s = series(history, dept)
    rows = []
    for o in pd.to_datetime(list(origins)):
        actual = s.loc[future_months(o)]
        base = seasonal_baseline(history, dept, o)
        kit = kit_sample_method(history, dept, o)
        months, paths = simulate(fit_flow(history, dept, o, events=events, half_life=half_life), n=n, seed=seed)
        model = summarise(months, paths).set_index(["metric", "forecast_month"])
        for k, m in enumerate(months):
            for metric in ["headcount_end", "exits"]:
                a = float(actual.loc[m, metric])
                f = model.loc[(metric, m)]
                rows.append({"origin": o, "month": m, "horizon": k + 1, "metric": metric, "actual": a,
                             "baseline": float(base.loc[m, metric]),
                             "kit_sample_method": float(kit.loc[m]) if metric == "headcount_end" else np.nan,
                             "model": f["forecast_value"],
                             "lower_80": f["lower_80"], "upper_80": f["upper_80"]})
    out = pd.DataFrame(rows)
    out["inside_80"] = (out["actual"] >= out["lower_80"]) & (out["actual"] <= out["upper_80"])
    return out


def error_table(bt: pd.DataFrame) -> pd.DataFrame:
    """MAE, mean error (bias) and MAPE per method, plus how often the actual fell inside the model's 80% range."""
    rows = []
    for metric, g in bt.groupby("metric", sort=False):
        for method in ["baseline", "kit_sample_method", "model"]:
            if g[method].isna().all():
                continue
            err = g[method] - g["actual"]
            rows.append({"metric": metric, "method": method, "MAE": err.abs().mean(), "mean error (bias)": err.mean(),
                         "MAPE %": (err.abs() / g["actual"]).mean() * 100 if metric == "headcount_end" else np.nan,
                         "inside 80% range": g["inside_80"].mean() if method == "model" else np.nan,
                         "forecasts": len(g)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ save / load (for the API in CX-17)
def model_info(models: dict) -> dict:
    def cm(c: CountModel) -> dict:
        return {"family": c.family, "alpha": round(c.alpha, 6), "months_left_out": c.left_out,
                "coefficients": {k: round(float(v), 6) for k, v in zip(c.columns, c.params)}}
    return {"half_life_months": HALF_LIFE, "harmonics": HARMONICS,
            "models": {d: {"hires": cm(m.hires), "exits": cm(m.exits)} for d, m in models.items()}}


def save_forecast(table: pd.DataFrame, info: dict, models_dir=None) -> str:
    path = (models_dir or ROOT / "models") / MODEL_FILE
    body = {"model_version": MODEL_VERSION, "status": "in use: planning forecast (CX-16)", "note": NOTE,
            "trained_through": table["trained_through"].iloc[0], "method": METHOD, **info,
            "rows": table.to_dict(orient="records")}
    path.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    return str(path)


def load_forecast(models_dir=None) -> dict:
    """Plain JSON: the forecast rows plus how they were made, readable on any library version."""
    return json.loads(((models_dir or ROOT / "models") / MODEL_FILE).read_text(encoding="utf-8"))
