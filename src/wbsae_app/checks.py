"""Assumption and fit checks of the Lao poverty map (report Figures 1-5), for one model.

* normality(): skewness, excess kurtosis, Shapiro-Wilk (at most 5,000 values, a random subsample above
  that) and Jarque-Bera, with a one-line reading; density_svg (kernel density with the normal curve),
  pp_svg and qq_svg: of welfare on the model scale and of the household residuals (Figures 1-3).
* xb_check(): the linear prediction x'b in the survey and in the census, by 100 quantiles of each, mean
  and standard deviation per quantile (Figure 4). The two should agree if the covariates measure the same
  thing in both files; gaps at the tails show where the census goes beyond the survey.
* twentile(): poverty lines at the 5th, 10th ... 95th percentiles of the survey's own distribution; the
  share below each line simulated from the model compared with the survey's (Figure 5), in percentage
  points and relative to the survey share (the Lao code plotted the relative difference). In-sample uses
  each survey area's own estimated effect, as the Lao check did (it flatters the model); out-of-sample
  refits the model without a tenth of the areas at a time and predicts those areas with a random area
  effect, which is how unsampled areas are estimated.
All on the scale of the model (after the transformation): shares below a line do not change under a
monotone transformation, so the percentiles can be taken there.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .diagnostics import H, W, _axes, _frame, moments

PCTS = list(range(5, 100, 5))


# ---------------------------------------------------------------- normality
def normality(x, seed: int = 20261205) -> dict:
    from scipy import stats
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    m = moments(x)
    out = {"n": int(x.size), "skew": m["skew"], "kurt": m["kurt"], "shapiro_w": np.nan, "shapiro_p": np.nan,
           "jarque_bera": np.nan, "jb_p": np.nan, "subsample": False}
    if x.size >= 8:
        s = x
        if x.size > 5000:
            s = np.random.default_rng(seed).choice(x, 5000, replace=False)
            out["subsample"] = True
        w, p = stats.shapiro(s)
        out["shapiro_w"], out["shapiro_p"] = float(w), float(p)
        jb = x.size * (m["skew"] ** 2 / 6 + m["kurt"] ** 2 / 24)
        out["jarque_bera"], out["jb_p"] = float(jb), float(math.exp(-jb / 2))
    out["reading"] = reading(out)
    return out


def reading(r: dict) -> str:
    sk, ku = r["skew"], r["kurt"]
    if not np.isfinite(sk):
        return "too few values"
    shape = ("close to normal" if abs(sk) < 0.5 and abs(ku) < 1 else
             "skewed to the " + ("right" if sk > 0 else "left") if abs(sk) >= 0.5 and abs(ku) < 1 else
             "heavier tails than normal" if ku >= 1 and abs(sk) < 0.5 else
             "skewed to the " + ("right" if sk > 0 else "left") + " with heavy tails")
    big = r["n"] > 2000
    test = ("" if not np.isfinite(r["shapiro_p"]) else
            " Shapiro-Wilk rejects normality" + (" (as it does for almost any large sample; judge by the shape)"
                                                 if big else "") if r["shapiro_p"] < 0.05 else
            " Shapiro-Wilk does not reject normality")
    return shape + "." + test + "."


def _kde(x, grid):
    x = x[np.isfinite(x)]
    bw = 1.06 * x.std() * x.size ** (-1 / 5) if x.size > 1 and x.std() > 0 else 1.0
    if x.size > 4000:
        x = np.random.default_rng(3).choice(x, 4000, replace=False)
    z = (grid[:, None] - x[None, :]) / bw
    return np.exp(-z ** 2 / 2).sum(1) / (x.size * bw * math.sqrt(2 * math.pi))


def density_svg(x, title: str) -> str:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if x.size < 8 or x.std() == 0:
        return _frame(title, "", "Not enough values.")
    mu, sd = x.mean(), x.std()
    lo, hi = float(np.quantile(x, 0.001)), float(np.quantile(x, 0.999))
    lo, hi = min(lo, mu - 3.5 * sd), max(hi, mu + 3.5 * sd)
    g = np.linspace(lo, hi, 160)
    kd = _kde(x, g)
    nd = np.exp(-((g - mu) / sd) ** 2 / 2) / (sd * math.sqrt(2 * math.pi))
    X, Y, p = _axes(lo, hi, 0, float(max(kd.max(), nd.max())) * 1.1)
    p.append('<polyline points="' + " ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in zip(g, nd))
             + '" fill="none" stroke="#c0392b" stroke-width="1.3" stroke-dasharray="5 3"/>')
    p.append('<polyline points="' + " ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in zip(g, kd))
             + '" fill="none" stroke="#123a7a" stroke-width="1.8"/>')
    m = moments(x)
    return _frame(title, "".join(p), f"Kernel density (blue) and normal density (red, dashed). Skewness "
                                     f"{m['skew']:.2f}, excess kurtosis {m['kurt']:.2f}.")


def _thin(a, b, k=800):
    if len(a) <= k:
        return a, b
    i = np.linspace(0, len(a) - 1, k).astype(int)
    return a[i], b[i]


def pp_svg(x, title: str) -> str:
    from scipy import stats
    x = np.sort(np.asarray(x, float)[np.isfinite(np.asarray(x, float))])
    if x.size < 8:
        return _frame(title, "", "Not enough values.")
    emp = (np.arange(1, x.size + 1) - 0.5) / x.size
    th = stats.norm.cdf((x - x.mean()) / x.std())
    X, Y, p = _axes(0, 1, 0, 1)
    p.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(1):.1f}" y2="{Y(1):.1f}" stroke="#9aa5b5" '
             'stroke-dasharray="4 3"/>')
    a, b = _thin(th, emp)
    p.append('<polyline points="' + " ".join(f"{X(u):.1f},{Y(v):.1f}" for u, v in zip(a, b))
             + '" fill="none" stroke="#123a7a" stroke-width="1.6"/>')
    dev = float(np.max(np.abs(th - emp)))
    return _frame(title, "".join(p), f"Normal probabilities (x) vs empirical (y). Largest gap {dev:.3f} "
                                     "(the middle of the distribution).")


def qq_svg(x, title: str) -> str:
    from scipy import stats
    x = np.sort(np.asarray(x, float)[np.isfinite(np.asarray(x, float))])
    if x.size < 8:
        return _frame(title, "", "Not enough values.")
    z = (x - x.mean()) / x.std()
    q = stats.norm.ppf((np.arange(1, x.size + 1) - 0.5) / x.size)
    lo, hi = float(min(q.min(), z.min())), float(max(q.max(), z.max()))
    X, Y, p = _axes(lo, hi, lo, hi)
    p.append(f'<line x1="{X(lo):.1f}" y1="{Y(lo):.1f}" x2="{X(hi):.1f}" y2="{Y(hi):.1f}" stroke="#9aa5b5" '
             'stroke-dasharray="4 3"/>')
    a, b = _thin(q, z)
    p += [f'<circle cx="{X(u):.1f}" cy="{Y(v):.1f}" r="1.4" fill="#123a7a"/>' for u, v in zip(a, b)]
    return _frame(title, "".join(p), "Normal quantiles (x) vs standardised values (y): points off the line at the "
                                     "ends are heavy or thin tails.")


# ---------------------------------------------------------------- weighted helpers
def wquantiles(x, w, qs):
    o = np.lexsort((w, x))
    x, w = x[o], w[o]
    c = np.cumsum(w) / w.sum()
    return np.interp(np.asarray(qs, float), c, x)


def wshare_below(x, w, z):
    return float(np.sum(w * (x < z)) / np.sum(w))


def _bins(x, w, k=100):
    """Quantile group 1..k of each value (weighted)."""
    o = np.argsort(x, kind="mergesort")
    c = np.cumsum(w[o]) / w.sum()
    g = np.empty(x.size, int)
    g[o] = np.minimum((c * k - 1e-9).astype(int) + 1, k)
    return g


# ---------------------------------------------------------------- xb check
def xb_check(cfg, fit: dict, cen: pd.DataFrame) -> Optional[dict]:
    """x'b in the survey (fitted rows) and in the census, mean and SD by 100 quantiles of each."""
    from .methods import census_pw
    d = fit["diag"]
    names, b = list(d["bnames"]), np.asarray(d["b"], float)
    xs = [n for n in names if n != "_cons"]
    if not all(n in cen for n in xs):
        return None
    Xc = cen[xs].astype(float).to_numpy()
    ok = np.isfinite(Xc).all(1)
    bx = np.array([b[names.index(n)] for n in xs])
    cons = b[names.index("_cons")] if "_cons" in names else 0.0
    xb_c = Xc[ok] @ bx + cons
    pw = census_pw(cfg)
    wc = cen[pw].astype(float).to_numpy()[ok] if pw and pw in cen else np.ones(ok.sum())
    xb_s, ws = np.asarray(d["yhat"], float), np.asarray(d["w"], float)
    rows = []
    gs, gc = _bins(xb_s, ws), _bins(xb_c, wc)
    for q in range(1, 101):
        a, c = xb_s[gs == q], xb_c[gc == q]
        rows.append({"quantile": q, "survey_mean": a.mean() if a.size else np.nan,
                     "survey_sd": a.std() if a.size > 1 else np.nan,
                     "census_mean": c.mean() if c.size else np.nan, "census_sd": c.std() if c.size > 1 else np.nan})
    t = pd.DataFrame(rows)
    t["gap"] = t["census_mean"] - t["survey_mean"]
    sd = float(np.sqrt(np.cov(xb_s, aweights=ws))) if xb_s.size > 1 else np.nan
    t["gap_in_sd"] = t["gap"] / sd
    mid = t[(t["quantile"] > 5) & (t["quantile"] <= 95)]
    summ = {"max_abs_gap_sd": float(t["gap_in_sd"].abs().max()), "mid_max_abs_gap_sd": float(mid["gap_in_sd"].abs().max()),
            "mean_survey": float(np.average(xb_s, weights=ws)), "mean_census": float(np.average(xb_c, weights=wc))}
    summ["reading"] = xb_reading(t, summ)
    return {"table": t, "summary": summ}


def xb_reading(t: pd.DataFrame, s: dict) -> str:
    if s["mid_max_abs_gap_sd"] < 0.1:
        r = "Survey and census predictions agree across the distribution"
        tails = t[(t["quantile"] <= 5) | (t["quantile"] > 95)]
        if tails["gap_in_sd"].abs().max() >= 0.1:
            r += " except at the " + ("bottom" if tails.loc[tails["gap_in_sd"].abs().idxmax(), "quantile"] <= 5
                                      else "top") + " 5%"
        return r + "."
    worst = int(t.loc[t["gap_in_sd"].abs().idxmax(), "quantile"])
    return (f"Survey and census predictions differ (largest gap {s['max_abs_gap_sd']:.2f} SD of the survey "
            f"prediction, at quantile {worst}): check the covariates that differ between the files (step 2).")


def xb_svg(t: pd.DataFrame, title: str = "Linear prediction x'b by quantile: survey vs census") -> str:
    v = np.r_[t["survey_mean"], t["census_mean"]]
    v = v[np.isfinite(v)]
    if v.size == 0:
        return _frame(title, "", "No values.")
    lo, hi = float(v.min()), float(v.max())
    pad = 0.04 * (hi - lo or 1)
    X, Y, p = _axes(1, 100, lo - pad, hi + pad)
    for col, color, dash in (("survey_mean", "#123a7a", ""), ("census_mean", "#e67e22", ' stroke-dasharray="5 3"')):
        s = t[["quantile", col]].dropna()
        p.append('<polyline points="' + " ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in zip(s["quantile"], s[col]))
                 + f'" fill="none" stroke="{color}" stroke-width="1.7"{dash}/>')
    p.append(f'<text x="{W-140}" y="40" font-size="10" fill="#123a7a">— survey</text>'
             f'<text x="{W-140}" y="54" font-size="10" fill="#e67e22">- - census</text>')
    return _frame(title, "".join(p), "Mean of x'b within each of 100 quantile groups of each file (Lao report, "
                                     "Figure 4).")


# ---------------------------------------------------------------- twentile check
def _sim_shares(mu, sd_area, area, s_eps, w, lines, reps, rng, eta_mean=None):
    """Mean over reps of the weighted share below each line of y* = mu + eta + eps."""
    ua, inv = np.unique(area, return_inverse=True)
    em = np.zeros(ua.size) if eta_mean is None else eta_mean
    acc = np.zeros(len(lines))
    for _ in range(reps):
        eta = em + sd_area * rng.standard_normal(ua.size)
        y = mu + eta[inv] + math.sqrt(s_eps) * rng.standard_normal(mu.size)
        acc += np.array([np.sum(w * (y < z)) for z in lines]) / w.sum()
    return acc / reps


def twentile(cfg, fit: dict, folds: int = 10, reps: int = 50, seed: int = 20261205,
             out_of_sample: bool = True) -> pd.DataFrame:
    import wbsae
    d = fit["diag"]
    y, X, w, area = (np.asarray(d["y"], float), np.asarray(d["X"], float), np.asarray(d["w"], float),
                     np.asarray(d["hh_area"]))
    lines = wquantiles(y, w, [p / 100 for p in PCTS])
    actual = np.array([wshare_below(y, w, z) for z in lines])
    rng = np.random.default_rng(seed)
    # in-sample: each area's own estimated effect (EB), with its uncertainty
    loc_a, loc_e = np.asarray(d["area"]), np.asarray(d["eta"], float)
    loc_v = np.asarray(d["eta_var"], float) if d.get("eta_var") is not None else np.zeros(loc_a.size)
    ua = np.unique(area)
    m_e = pd.Series(loc_e, index=loc_a).reindex(ua).fillna(0).to_numpy()
    m_v = pd.Series(loc_v, index=loc_a).reindex(ua).fillna(fit["sigma_eta2"]).to_numpy()
    ins = _sim_shares(np.asarray(d["yhat"], float), np.sqrt(np.clip(m_v, 0, None)), area, fit["sigma_eps2"], w,
                      lines, reps, rng, eta_mean=m_e)
    t = pd.DataFrame({"percentile": PCTS, "line_model_scale": lines, "survey_%": 100 * actual,
                      "in_sample_%": 100 * ins})
    if out_of_sample:
        cols = [f"x{i:04d}" for i in range(X.shape[1] - 1)]   # fit_lmm sorts names
        D = pd.DataFrame(X[:, :-1], columns=cols)
        D["y"], D["area"], D["w"] = y, area, w
        folds = max(2, min(folds, len(ua)))
        fold_of = {a: i % folds for i, a in enumerate(np.random.default_rng(seed).permutation(ua))}
        f = np.array([fold_of[a] for a in area])
        varest = "ell" if cfg.method in ("elleb", "ell") else "h3"
        cnt = np.zeros(len(lines))
        wsum, used, failed = 0.0, 0, 0
        for k in range(folds):
            tr, te = f != k, f == k
            if te.sum() == 0 or tr.sum() == 0:
                continue
            try:   # a refit on few areas can fail (area-effect variance below zero): skip that fold only
                res = wbsae.fit_lmm(D[tr].reset_index(drop=True), "y", cols, "area", weights="w", varest=varest)
            except Exception:  # noqa: BLE001
                failed += 1
                continue
            r = res.fit
            # a refit can drop a covariate that is collinear in the training areas: predict with what it kept
            mu = res.predict_xb(D[te])
            cnt += _sim_shares(mu, math.sqrt(max(float(r.sigma_eta2), 0.0)), area[te], float(r.sigma_eps2), w[te],
                               lines, reps, rng) * w[te].sum()
            wsum += w[te].sum()
            used += 1
        if used:
            t["out_of_sample_%"] = 100 * cnt / wsum
        t.attrs["folds_used"], t.attrs["folds_failed"] = used, failed
    for c in ("in_sample", "out_of_sample"):
        if f"{c}_%" in t:
            t[f"{c}_diff_pp"] = t[f"{c}_%"] - t["survey_%"]
            t[f"{c}_diff_rel_%"] = 100 * t[f"{c}_diff_pp"] / t["survey_%"]
    return t


def twentile_summary(t: pd.DataFrame) -> dict:
    out = {}
    for c in ("in_sample", "out_of_sample"):
        if f"{c}_diff_pp" in t:
            out[f"{c}_mean_abs_pp"] = float(t[f"{c}_diff_pp"].abs().mean())
            out[f"{c}_max_abs_pp"] = float(t[f"{c}_diff_pp"].abs().max())
    k = "out_of_sample" if "out_of_sample_diff_pp" in t else "in_sample"
    out["folds_used"], out["folds_failed"] = t.attrs.get("folds_used", 0), t.attrs.get("folds_failed", 0)
    worst = t.loc[t[f"{k}_diff_pp"].abs().idxmax()]
    m = out[f"{k}_mean_abs_pp"]
    out["reading"] = (("The model reproduces the survey's distribution well" if m < 1 else
                       "The model reproduces the survey's distribution reasonably" if m < 2.5 else
                       "The model does not reproduce the survey's distribution well")
                      + f" ({'out-of-sample' if k == 'out_of_sample' else 'in-sample'}: mean absolute gap {m:.1f} "
                      f"points; largest {worst[f'{k}_diff_pp']:+.1f} points at the {int(worst['percentile'])}th "
                      "percentile)."
                      + (f" {out['folds_failed']} of {out['folds_used'] + out['folds_failed']} out-of-sample refits "
                         "failed (too few areas) and were left out." if out["folds_failed"] and out["folds_used"] else "")
                      + (" No out-of-sample refit succeeded (too few areas): in-sample only." if not out["folds_used"]
                         and out["folds_failed"] else ""))
    return out


def twentile_svg(t: pd.DataFrame, relative: bool = False) -> str:
    key = "diff_rel_%" if relative else "diff_pp"
    cols = [(c, color) for c, color in (("in_sample", "#9cc3ea"), ("out_of_sample", "#123a7a"))
            if f"{c}_{key}" in t]
    v = np.r_[tuple(t[f"{c}_{key}"].to_numpy() for c, _ in cols)]
    v = v[np.isfinite(v)]
    lim = float(max(np.abs(v).max() if v.size else 1, 1)) * 1.15
    X, Y, p = _axes(0, 100, -lim, lim)
    p.append(f'<line x1="{X(0):.1f}" x2="{X(100):.1f}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="#9aa5b5" '
             'stroke-dasharray="3 3"/>')
    for c, color in cols:
        p.append('<polyline points="' + " ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in zip(t["percentile"],
                                                                                         t[f"{c}_{key}"]))
                 + f'" fill="none" stroke="{color}" stroke-width="1.8"/>')
        p += [f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="2.4" fill="{color}"/>'
              for a, b in zip(t["percentile"], t[f"{c}_{key}"])]
    p.append(f'<text x="{W-160}" y="40" font-size="10" fill="#9cc3ea">● in-sample</text>'
             f'<text x="{W-160}" y="54" font-size="10" fill="#123a7a">● out-of-sample</text>')
    unit = "% of the survey share" if relative else "percentage points"
    return _frame("Twentile check: model minus survey share below each percentile line", "".join(p),
                  f"x: survey percentile used as the line; y: model minus survey, {unit} (Lao Figure 5).")


# ---------------------------------------------------------------- all checks for one model
def run_all(cfg, svy: pd.DataFrame, cen: Optional[pd.DataFrame] = None, folds: int = 10, reps: int = 50,
            fit: Optional[dict] = None) -> dict:
    from . import fitmodel
    fit = fit or fitmodel.fit(cfg, svy)
    d = fit["diag"]
    y, eps = np.asarray(d["y"], float), np.asarray(d["eps"], float)
    eta = np.asarray(d["eta"], float)
    norm = {"Welfare (model scale)": normality(y), "Household residuals": normality(eps),
            "Area effects": normality(eta)}
    figs = {"check_density_welfare.svg": density_svg(y, "Welfare on the model scale: density"),
            "check_density_residuals.svg": density_svg(eps, "Household residuals: density"),
            "check_pp_residuals.svg": pp_svg(eps, "Household residuals: P-P plot"),
            "check_qq_residuals.svg": qq_svg(eps, "Household residuals: Q-Q plot"),
            "check_qq_welfare.svg": qq_svg(y, "Welfare on the model scale: Q-Q plot")}
    out = {"fit": fit, "normality": pd.DataFrame([{"variable": k, **v} for k, v in norm.items()]), "figs": figs}
    if cen is not None:
        xb = xb_check(cfg, fit, cen)
        if xb:
            out["xb"] = xb
            figs["check_xb_by_quantile.svg"] = xb_svg(xb["table"])
    tw = twentile(cfg, fit, folds=folds, reps=reps)
    out["twentile"] = tw
    out["twentile_summary"] = twentile_summary(tw)
    figs["check_twentile_pp.svg"] = twentile_svg(tw)
    figs["check_twentile_relative.svg"] = twentile_svg(tw, relative=True)
    return out


def summary_row(r: dict) -> dict:
    """Numbers for the model's json and the by-model sheet."""
    nm = r["normality"].set_index("variable")
    out = {"eps_shapiro_p": float(nm.loc["Household residuals", "shapiro_p"]),
           "y_skew": float(nm.loc["Welfare (model scale)", "skew"]),
           "y_kurt": float(nm.loc["Welfare (model scale)", "kurt"])}
    if "xb" in r:
        out["xb_gap_max"] = r["xb"]["summary"]["max_abs_gap_sd"]
    ts = r["twentile_summary"]
    out["twentile_mean_abs_pp"] = ts.get("out_of_sample_mean_abs_pp", ts.get("in_sample_mean_abs_pp"))
    out["normality_reading"] = "Residuals: " + str(nm.loc["Household residuals", "reading"])
    out["xb_reading"] = r["xb"]["summary"]["reading"] if "xb" in r else ""
    out["twentile_reading"] = ts.get("reading", "")
    return out
