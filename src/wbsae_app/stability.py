"""Stability and out-of-sample check of the first-stage model (PovMap guidelines, Lanjouw).

Survey areas are split at random into k groups. For each group the model is refitted without it
("training"), and then used to predict the left-out areas, with no area effect: exactly the
situation of census areas that are not in the survey.

* Stability: how far each coefficient and R2 move across the k fits. Coefficients that change sign
  or move by more than 2 standard errors point to over-fitting (often from area-level covariates).
* Out-of-sample prediction: predicted vs actual mean welfare (model scale) of the left-out areas and,
  for log or untransformed welfare with fixed poverty lines, the predicted vs actual headcount. A
  systematic difference over all left-out areas means the model does not travel to new areas.

Household sampling weights are used throughout; this checks the model on its own terms, not the
final estimates.
"""
from __future__ import annotations

import math
from typing import List

import numpy as np
import pandas as pd

from .fitmodel import Y, _data, _varest
from .methods import METHODS
from .prep import require_model_sample


def _phi(x):
    return 0.5 * (1 + np.vectorize(math.erf)(x / math.sqrt(2)))


def _fit(cfg, d):
    import wbsae
    kw = {}
    if METHODS[cfg.method].zvar:
        for k in ("zvar", "yhat", "yhat2"):
            if getattr(cfg, k):
                kw[k] = list(getattr(cfg, k))
    return wbsae.fit_lmm(d, Y, list(cfg.covariates), cfg.area, weights=cfg.survey_weight, varest=_varest(cfg), **kw)


def check(cfg, svy: pd.DataFrame, k: int = 10, seed: int = 20261126) -> dict:
    require_model_sample(cfg, svy)
    d = _data(cfg, svy)
    cols = [Y, cfg.area] + list(cfg.covariates) + ([cfg.survey_weight] if cfg.survey_weight else [])
    d = d.dropna(subset=list(dict.fromkeys(cols)))
    require_model_sample(cfg, d)
    areas = np.unique(d[cfg.area].to_numpy())
    k = int(min(k, max(2, len(areas) // 5)))
    rng = np.random.default_rng(seed)
    folds = np.array_split(rng.permutation(areas), k)
    full = _fit(cfg, d)
    names = list(full.bnames)
    xvars = list(full.prep.xvars)
    b_full = np.asarray(full.fit.b_gls, float)
    se_full = np.sqrt(np.diag(full.fit.V_gls)) if full.fit.V_gls is not None else np.full(b_full.size, np.nan)
    line = None
    if cfg.transform in ("none", "log") and cfg.plines and not cfg.plinevar:
        from .methods import on_log_scale
        z = float(cfg.plines[0])
        line = math.log(z) if on_log_scale(cfg) else z
    betas, frows, arows = [], [], []
    for i, fa in enumerate(folds, 1):
        hold = d[cfg.area].isin(fa).to_numpy()
        tr, te = d[~hold], d[hold]
        try:
            res = _fit(cfg, tr)
        except Exception as e:  # noqa: BLE001
            frows.append({"fold": i, "areas_left_out": len(fa), "error": str(e)})
            continue
        f = res.fit
        b = np.asarray(f.b_gls, float)
        if list(res.bnames) != names:            # a covariate dropped (e.g. constant in this fold)
            b = pd.Series(b, index=list(res.bnames)).reindex(names).to_numpy()
        betas.append(b)
        X = np.column_stack([te[v].to_numpy(float) for v in xvars] + [np.ones(len(te))])
        yhat = X @ np.nan_to_num(b)
        w = te[cfg.survey_weight].to_numpy(float) if cfg.survey_weight else np.ones(len(te))
        y = te[Y].to_numpy(float)
        sig = math.sqrt(f.sigma_eta2 + f.sigma_eps2)
        frows.append({"fold": i, "areas_left_out": len(fa), "households_left_out": int(len(te)),
                      "r2": float(f.ols.r2), "area_share": float(f.sigma_eta2 / (f.sigma_eta2 + f.sigma_eps2)),
                      "actual_mean": float(np.sum(w * y) / w.sum()), "predicted_mean": float(np.sum(w * yhat) / w.sum())})
        for a in fa:
            m = te[cfg.area].to_numpy() == a
            if not m.any():
                continue
            ww = w[m]
            row = {"area": int(a), "fold": i, "n": int(m.sum()), "weight": float(ww.sum()),
                   "actual": float(np.sum(ww * y[m]) / ww.sum()), "predicted": float(np.sum(ww * yhat[m]) / ww.sum())}
            if line is not None:
                row["hc_actual"] = float(np.sum(ww * (y[m] < line)) / ww.sum())
                row["hc_predicted"] = float(np.sum(ww * _phi((line - yhat[m]) / sig)) / ww.sum())
            arows.append(row)
    B = np.vstack(betas) if betas else np.empty((0, len(names)))
    coef = pd.DataFrame({"variable": names, "full": b_full, "se": se_full,
                         "min": np.nanmin(B, axis=0) if len(B) else np.nan,
                         "max": np.nanmax(B, axis=0) if len(B) else np.nan})
    coef["max_shift_se"] = (np.nanmax(np.abs(B - b_full), axis=0) / se_full) if len(B) else np.nan
    coef["sign_change"] = (np.sign(coef["min"]) != np.sign(coef["max"])) & (coef["variable"] != "_cons")
    folds_df = pd.DataFrame(frows)
    areas_df = pd.DataFrame(arows)
    out = {"k": k, "coef": coef, "folds": folds_df, "areas": areas_df, "full_r2": float(full.fit.ols.r2),
           "has_headcount": line is not None, "summary": _summary(areas_df, line is not None)}
    out["warnings"] = warnings(out, cfg)
    return out


def _bias(a: pd.DataFrame, act: str, pred: str) -> dict:
    """Weighted mean difference over left-out areas, its standard error across areas, and correlation."""
    diff = a[pred] - a[act]
    w = a["weight"] / a["weight"].sum()
    bias = float(np.sum(w * diff))
    se = float(np.sqrt(np.sum(w ** 2 * (diff - bias) ** 2)))
    return {"bias": bias, "se": se, "corr": float(np.corrcoef(a[act], a[pred])[0, 1]) if len(a) > 2 else np.nan,
            "rmse": float(np.sqrt(np.sum(w * diff ** 2)))}


def _summary(a: pd.DataFrame, hc: bool) -> dict:
    if a.empty:
        return {}
    s = {"mean": _bias(a, "actual", "predicted")}
    if hc:
        s["headcount"] = _bias(a, "hc_actual", "hc_predicted")
    return s


def warnings(r: dict, cfg) -> List[str]:
    w = []
    c = r["coef"][r["coef"]["variable"] != "_cons"]
    flips = c[c["sign_change"]]
    if len(flips):
        w.append("Coefficients change sign across the fits: " + ", ".join(flips["variable"])
                 + ". They are not stable; consider dropping them.")
    big = c[(c["max_shift_se"] > 2) & ~c["sign_change"]]
    if len(big):
        w.append("Coefficients move by more than 2 standard errors when some areas are left out: "
                 + ", ".join(f"{v} ({x:.1f} SE)" for v, x in zip(big["variable"], big["max_shift_se"]))
                 + ". The model may be fitted to a few areas (over-fitting).")
    f = r["folds"]
    if "r2" in f and f["r2"].notna().any() and f["r2"].max() - f["r2"].min() > 0.1:
        w.append(f"R² ranges from {f['r2'].min():.2f} to {f['r2'].max():.2f} across the fits.")
    for key, label in (("mean", "mean welfare (model scale)"), ("headcount", "headcount")):
        s = r["summary"].get(key)
        if s and abs(s["bias"]) > 2.58 * s["se"] and s["se"] > 0:
            w.append(f"Left-out areas: predicted {label} differs systematically from the actual one "
                     f"(difference {s['bias']:+.3f}, SE {s['se']:.3f}). The model may not travel to areas outside "
                     "the survey.")
    return w


def heldout_svg(a: pd.DataFrame, act: str, pred: str, title: str, share: bool = False) -> str:
    """Left-out areas: actual (x) vs predicted (y)."""
    import html as _h

    from .diagnostics import H, W, _axes, _frame
    if a.empty:
        return _frame(title, "", "No left-out areas.")
    lo = float(min(a[act].min(), a[pred].min()))
    hi = float(max(a[act].max(), a[pred].max()))
    pad = 0.04 * (hi - lo or 1)
    lo, hi = lo - pad, hi + pad
    if share:
        lo, hi = max(lo, 0.0), min(hi, 1.0)
    X, Y, p = _axes(lo, hi, lo, hi)
    p.append(f'<line x1="{X(lo):.1f}" y1="{Y(lo):.1f}" x2="{X(hi):.1f}" y2="{Y(hi):.1f}" stroke="#9aa5b5" '
             f'stroke-dasharray="4 3"/>')
    for r in a.itertuples():
        x, y = getattr(r, act), getattr(r, pred)
        p.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="2.6" fill="#123a7a" fill-opacity=".55">'
                 f'<title>{_h.escape(f"Area {r.area}: actual {x:.3f}, predicted {y:.3f}, {r.n} households")}</title>'
                 f'</circle>')
    return _frame(title, "".join(p), "x: actual (survey) · y: predicted from the model fitted without the area.")
