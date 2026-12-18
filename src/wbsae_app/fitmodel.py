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
from itertools import combinations
from types import SimpleNamespace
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
    """Select covariates with the Lao procedure, stepwise methods or vselect-style OLS subsets."""
    import wbsae
    from statsmodels.regression.linear_model import WLS

    d = _data(cfg, svy)
    candidates = list(dict.fromkeys(cfg.covariates))
    candidates = [v for v in candidates if v in d and v != Y]
    if len(candidates) < 1:
        raise RuntimeError("There are no candidate covariates")

    needed = [Y, cfg.area] + candidates
    if cfg.survey_weight:
        needed.append(cfg.survey_weight)
    complete = d[list(dict.fromkeys(needed))].dropna()
    w = complete[cfg.survey_weight].astype(float).to_numpy() if cfg.survey_weight else None
    log = []

    post_vif = wbsae.stepvif(
        complete, candidates, w if w is not None else np.ones(len(complete)), float(vif)
    )
    vif_dropped = [v for v in candidates if v not in post_vif]
    if vif_dropped:
        log.append("VIF > " + f"{vif:g}: dropped " + ", ".join(vif_dropped))

    def fit_ols(names):
        X = complete[list(names)].to_numpy(float)
        X = np.column_stack([np.ones(len(X)), X])
        yy = complete[Y].to_numpy(float)
        model = WLS(yy, X, weights=w).fit() if w is not None else WLS(yy, X).fit()
        return model

    def names_from_fit(model, names):
        p = model.pvalues
        return {name: float(p[i + 1]) for i, name in enumerate(names)}

    pr_rate = float(pr) / 100.0

    if method == "sae_auto":
        keep = list(post_vif)
        while keep:
            model = fit_ols(keep)
            ps = names_from_fit(model, keep)
            bad = [v for v in keep if ps[v] > 0.20]
            if not bad:
                break
            remove = max(bad, key=lambda v: ps[v])
            keep.remove(remove)
            log.append(f"Backward p-value < 0.20: removed {remove} (p={ps[remove]:.4f})")
        if not keep:
            raise RuntimeError("No variables remain after backward p-value selection")
        try:
            a = wbsae.model_auto(
                complete, Y, keep, cfg.area, weights=cfg.survey_weight,
                varest=_varest(cfg), pr=pr_rate * 100, stepvif_threshold=float(vif),
                method="stepwise", verbose=False,
            )
            zvar, yhat, yhat2 = list(a.zvarlist), list(a.yhatlist), list(a.yhat2list)
        except Exception:
            zvar, yhat, yhat2 = [], [], []

        selected = list(keep)
        while selected:
            kw = {}
            if zvar:
                kw["zvar"] = zvar
            if yhat:
                kw["yhat"] = yhat
            if yhat2:
                kw["yhat2"] = yhat2
            fitted = wbsae.fit_lmm(
                complete, Y, selected, cfg.area, weights=cfg.survey_weight,
                varest=_varest(cfg), **kw
            )
            tab = fitted.coef_table("gls").drop(index="_cons", errors="ignore")
            bad = tab.loc[tab["p_value"] > pr_rate]
            if bad.empty:
                break
            remove = bad["p_value"].idxmax()
            selected.remove(remove)
            log.append(f"Final GLS p < {pr:g}%: removed {remove}")
        return SimpleNamespace(
            xvarlist=selected, zvarlist=zvar, yhatlist=yhat, yhat2list=yhat2,
            log=log, method="sae auto model", capped=False, scores=[],
        )

    if method in ("stepwise_backward", "stepwise_forward"):
        if method == "stepwise_backward":
            keep = list(post_vif)
            while keep:
                ps = names_from_fit(fit_ols(keep), keep)
                bad = [v for v in keep if ps[v] > pr_rate]
                if not bad:
                    break
                remove = max(bad, key=lambda v: ps[v])
                keep.remove(remove)
                log.append(f"Backward p-value {pr:g}%: removed {remove} (p={ps[remove]:.4f})")
        else:
            keep = []
            remaining = list(post_vif)
            while remaining:
                choices = []
                for v in remaining:
                    ps = names_from_fit(fit_ols(keep + [v]), keep + [v])
                    choices.append((ps[v], v))
                p, add = min(choices)
                if p >= pr_rate:
                    break
                keep.append(add)
                remaining.remove(add)
                log.append(f"Forward p-value {pr:g}%: added {add} (p={p:.4f})")
        return SimpleNamespace(
            xvarlist=keep, zvarlist=[], yhatlist=[], yhat2list=[],
            log=log, method="Stepwise", capped=False, scores=[],
        )

    if method in ("aic_backward", "aic_forward", "vselect_forward", "vselect_backward"):
        keep = list(post_vif) if "backward" in method else []
        remaining = [] if "backward" in method else list(post_vif)
        if "backward" in method:
            while len(keep) > 1:
                base = fit_ols(keep).aic
                choices = []
                for v in keep:
                    trial = [x for x in keep if x != v]
                    if trial:
                        choices.append((fit_ols(trial).aic, v))
                score, remove = min(choices)
                if score >= base:
                    break
                keep.remove(remove)
                log.append(f"Backward AIC: removed {remove}")
        else:
            while remaining:
                choices = []
                for v in remaining:
                    trial = keep + [v]
                    choices.append((fit_ols(trial).aic, v))
                score, add = min(choices)
                base = fit_ols(keep).aic if keep else -2 * np.inf
                if keep and score >= base:
                    break
                keep.append(add)
                remaining.remove(add)
                log.append(f"Forward AIC: added {add}")
        return SimpleNamespace(
            xvarlist=keep, zvarlist=[], yhatlist=[], yhat2list=[],
            log=log, method="AIC stepwise", capped=False, scores=[],
        )

    if method.startswith("vselect"):
        candidates = post_vif
        capped = len(candidates) > 25
        candidates = candidates[:25]
        if method == "vselect_forward":
            keep, remaining = [], list(candidates)
            while remaining:
                choices = [(fit_ols(keep + [v]).aic, v) for v in remaining]
                score, add = min(choices)
                base = fit_ols(keep).aic if keep else -2 * np.inf
                if keep and score >= base:
                    break
                keep.append(add)
                remaining.remove(add)
            return SimpleNamespace(xvarlist=keep, zvarlist=[], yhatlist=[], yhat2list=[],
                                   log=log + (["Candidate cap: 25 covariates"] if capped else []),
                                   method="vselect forward", capped=capped, scores=[])
        if method == "vselect_backward":
            keep = list(candidates)
            while len(keep) > 1:
                base = fit_ols(keep).aic
                choices = [(fit_ols([x for x in keep if x != v]).aic, v) for v in keep]
                score, remove = min(choices)
                if score >= base:
                    break
                keep.remove(remove)
            return SimpleNamespace(xvarlist=keep, zvarlist=[], yhatlist=[], yhat2list=[],
                                   log=log + (["Candidate cap: 25 covariates"] if capped else []),
                                   method="vselect backward", capped=capped, scores=[])

        best_by_size = {}
        yy = complete[Y].to_numpy(float)
        n = len(complete)
        for size in range(1, len(candidates) + 1):
            best = None
            for subset in combinations(candidates, size):
                model = fit_ols(list(subset))
                k = size + 1
                aic = model.aic
                aicc = aic + (2 * k * (k + 1) / max(n - k - 1, 1))
                bic = model.bic
                adj_r2 = 1 - (1 - model.rsquared) * (n - 1) / max(n - k, 1)
                score = {"aic": aic, "aicc": aicc, "bic": bic, "adj_r2": adj_r2}
                rank = score[cfg.selection_metric if cfg.selection_metric in score else "aic"]
                if cfg.selection_metric == "adj_r2":
                    rank = -rank
                if best is None or rank < best[0]:
                    best = (rank, subset, score)
            best_by_size[size] = best
        metric = cfg.selection_metric if cfg.selection_metric in ("aic", "aicc", "bic", "adj_r2") else "aic"
        ranked = sorted(best_by_size.items(), key=lambda item: (
            item[1][2][metric] if metric != "adj_r2" else -item[1][2][metric]
        ))
        chosen = ranked[0][1][1]
        scores = [
            {"size": size, "variables": list(best[1]), "aic": best[2]["aic"],
             "aicc": best[2]["aicc"], "bic": best[2]["bic"], "adj_r2": best[2]["adj_r2"]}
            for size, best in sorted(best_by_size.items())
        ]
        return SimpleNamespace(xvarlist=list(chosen), zvarlist=[], yhatlist=[], yhat2list=[],
                               log=log + (["Candidate cap: 25 covariates"] if capped else []),
                               method=f"vselect best subsets ({metric.upper()})", capped=capped, scores=scores)

    raise ValueError("Unknown covariate-selection method")
