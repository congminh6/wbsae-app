"""Model check before simulating: fit the first stage and report what Lanjouw's guidelines look at.

* R2 of the welfare model (often 0.5 or more; below about 0.35 the method works poorly, more so
  the finer the areas),
* the area-effect share of the residual variance (area means of census variables can reduce it),
* coefficients, p-values and variance inflation factors,
* rules of thumb: at most sqrt(n) household regressors and sqrt(number of survey areas) area-level
  regressors; VIF above 5-10 signals collinearity; p-values above 0.15 are imprecise.

`select` runs wbsae.model_auto (VIF screening, then stepwise or forward-AIC selection of the welfare
model, then of the alpha model).
"""
from __future__ import annotations

import math
from typing import List

import numpy as np
import pandas as pd

from .methods import METHODS
from .prep import derived_names, require_model_sample

Y = "_wbsae_y"


def _varest(cfg) -> str:
    return "ell" if cfg.method in ("elleb", "ell") else "h3"


def model_y(cfg, svy: pd.DataFrame) -> pd.Series:
    """Welfare on the scale the model uses (after the chosen transformation)."""
    import wbsae
    from .methods import model_var
    y = svy[model_var(cfg)].astype(float)            # welfare, or ln(welfare) for "log"
    w = svy[cfg.survey_weight].astype(float).to_numpy() if cfg.survey_weight else None
    ok = y.notna().to_numpy()
    out = pd.Series(np.nan, index=svy.index)
    if cfg.transform in ("none", "log"):
        return y
    if cfg.transform == "bcox":
        out[ok] = wbsae.bcskew0(y[ok].to_numpy()).values
    elif cfg.transform == "lnskew":
        out[ok] = wbsae.lnskew0(y[ok].to_numpy()).values
    elif cfg.transform == "lnskew_w":
        out[ok] = wbsae.lnskew0(y[ok].to_numpy(), weights=w[ok] if w is not None else None).values
    return out


def _data(cfg, svy):
    d = svy.copy()
    d[Y] = model_y(cfg, svy)
    return d


def fit(cfg, svy: pd.DataFrame) -> dict:
    """First-stage fit with diagnostics. `svy` must be the prepared survey (prep.prepare)."""
    import wbsae
    require_model_sample(cfg, svy)
    d = _data(cfg, svy)
    m = METHODS[cfg.method]
    kw = {}
    if m.zvar:
        for k in ("zvar", "yhat", "yhat2"):
            if getattr(cfg, k):
                kw[k] = list(getattr(cfg, k))
    res = wbsae.fit_lmm(d, Y, list(cfg.covariates), cfg.area, weights=cfg.survey_weight, varest=_varest(cfg), **kw)
    f = res.fit
    names = list(res.bnames)
    b = np.asarray(f.b_gls, dtype=float)
    se = np.sqrt(np.diag(f.V_gls)) if f.V_gls is not None else np.full(b.size, np.nan)
    z = b / se
    p = np.array([math.erfc(abs(v) / math.sqrt(2)) if np.isfinite(v) else np.nan for v in z])
    X = res.prep.X[:, :-1]                     # without the constant
    vifs = wbsae.vif(X, res.prep.w) if X.shape[1] > 1 else np.ones(X.shape[1])
    coef = pd.DataFrame({"variable": names, "coef": b, "se": se, "p": p,
                         "vif": list(vifs) + [np.nan] * (len(names) - len(vifs))})
    n = int(f.ols.N)
    n_areas = int(len(np.unique(res.prep.area)))
    area_level = set(derived_names(cfg))
    k_hh = len([c for c in cfg.covariates if c not in area_level])
    k_area = len([c for c in cfg.covariates if c in area_level])
    share = f.sigma_eta2 / (f.sigma_eta2 + f.sigma_eps2) if (f.sigma_eta2 + f.sigma_eps2) > 0 else np.nan
    out = {"n": n, "n_areas": n_areas, "k": len(cfg.covariates), "k_household": k_hh, "k_area": k_area,
           "r2": float(f.ols.r2), "r2_adj": float(f.ols.r2_a), "sigma_eta2": float(f.sigma_eta2),
           "sigma_eps2": float(f.sigma_eps2), "area_share": float(share), "coef": coef,
           "summary": res.summary()}
    yhat = res.prep.X @ b
    loc = np.asarray(f.loc)
    from .diagnostics import hetero_ratio
    out["diag"] = {"y": np.asarray(res.prep.y, float), "yhat": yhat, "eps": np.asarray(f.eps, float),
                   "area": loc[:, 0], "eta": loc[:, 1], "eta_var": loc[:, 2] if loc.shape[1] > 2 else None,
                   "X": np.asarray(res.prep.X, float), "w": np.asarray(res.prep.w, float) if res.prep.w is not None
                   else np.ones(len(yhat)), "hh_area": np.asarray(res.prep.area), "b": b, "bnames": names}
    out["diag"]["hetero_ratio"] = hetero_ratio(yhat, out["diag"]["eps"])
    out["warnings"] = warnings(out)
    return out


def warnings(r: dict) -> List[str]:
    w = []
    if r["r2"] < 0.35:
        w.append(f"R² is {r['r2']:.2f}. Below about 0.35 the estimates tend to be poor, more so for small areas: "
                 "look for more covariates (household, housing, assets, area means).")
    if r["k_household"] > math.sqrt(r["n"]):
        w.append(f"{r['k_household']} household-level covariates for {r['n']:,} households: more than √n "
                 f"({math.sqrt(r['n']):.0f}). Risk of over-fitting.")
    if r["k_area"] > math.sqrt(r["n_areas"]):
        w.append(f"{r['k_area']} area-level covariates for {r['n_areas']} survey areas: more than √(areas) "
                 f"({math.sqrt(r['n_areas']):.0f}). Area-level variables over-fit quickly.")
    c = r["coef"][r["coef"]["variable"] != "_cons"]
    hi_vif = c[c["vif"] > 5]
    if len(hi_vif):
        w.append("High variance inflation (VIF > 5): " + ", ".join(f"{v} ({x:.1f})" for v, x in
                                                                    zip(hi_vif["variable"], hi_vif["vif"]))
                 + ". These covariates are strongly correlated with others; consider dropping one.")
    imprecise = c[c["p"] > 0.15]
    if len(imprecise):
        w.append("Imprecise coefficients (p > 0.15): " + ", ".join(imprecise["variable"])
                 + ". Consider dropping them.")
    return w


def select(cfg, svy: pd.DataFrame, method: str = "stepwise", pr: float = 5.0, vif: float = 5.0):
    """`pr`: significance level in percent (as in Stata and wbsae)."""
    # wbsae.model_auto on the current covariates as the candidate pool
    import wbsae
    d = _data(cfg, svy)
    return wbsae.model_auto(d, Y, list(cfg.covariates), cfg.area, weights=cfg.survey_weight,
                            varest=_varest(cfg), pr=pr, stepvif_threshold=vif,
                            method="vselect" if method == "aic" else method, verbose=False)
