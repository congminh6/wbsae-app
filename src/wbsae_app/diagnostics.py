"""Diagnostic plots of the first-stage model (SVG, no plotting library).

* area effects with their 95% intervals, sorted: which survey areas the covariates under- or
  over-predict;
* predicted vs actual welfare (model scale);
* distribution of the standardised area effects and household errors against a normal curve, with
  skewness and excess kurtosis: is the transformation adequate, are normal errors reasonable;
* mean squared household error by decile of the prediction: is there heteroskedasticity that an
  alpha model should capture.
"""
from __future__ import annotations

import html
import math
from typing import List

import numpy as np

W, H = 520, 300
FONT = 'font-family="system-ui,sans-serif"'


def _frame(title: str, body: str, note: str = "") -> str:
    return (f'<svg viewBox="0 0 {W} {H}" width="100%" style="max-width:{W}px" role="img" '
            f'aria-label="{html.escape(title)}" {FONT}>'
            f'<text x="8" y="16" font-size="12" font-weight="600" fill="#1c2530">{html.escape(title)}</text>'
            f'{body}<text x="8" y="{H-6}" font-size="10" fill="#5f6b7a">{html.escape(note)}</text></svg>')


def _axes(lo, hi, ylo, yhi, L=46, R=12, T=26, B=40, xticks=True):
    X = lambda v: L + (W - L - R) * (v - lo) / (hi - lo)  # noqa: E731
    Y = lambda v: T + (H - T - B) * (1 - (v - ylo) / (yhi - ylo))  # noqa: E731
    p = [f'<line x1="{L}" x2="{W-R}" y1="{H-B}" y2="{H-B}" stroke="#ccd3de"/>']
    tidy = lambda v, span: 0.0 if abs(v) < 1e-6 * (abs(span) or 1) else v  # noqa: E731
    for k in range(5):
        v = tidy(ylo + (yhi - ylo) * k / 4, yhi - ylo)
        p.append(f'<text x="{L-4}" y="{Y(v)+3:.1f}" font-size="9" text-anchor="end" fill="#5f6b7a">{v:.3g}</text>'
                 f'<line x1="{L}" x2="{W-R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#eef1f6"/>')
    for k in range(5 if xticks else 0):
        v = tidy(lo + (hi - lo) * k / 4, hi - lo)
        p.append(f'<text x="{X(v):.1f}" y="{H-B+12}" font-size="9" text-anchor="middle" fill="#5f6b7a">{v:.3g}</text>')
    return X, Y, p


def moments(x) -> dict:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if x.size < 3:
        return {"skew": np.nan, "kurt": np.nan, "n": int(x.size)}
    z = (x - x.mean()) / x.std()
    return {"skew": float(np.mean(z ** 3)), "kurt": float(np.mean(z ** 4) - 3), "n": int(x.size)}


def area_effects_svg(eta, var) -> str:
    eta = np.asarray(eta, float)
    se = np.sqrt(np.asarray(var, float)) if var is not None else np.zeros_like(eta)
    o = np.argsort(eta)
    eta, se = eta[o], se[o]
    lo, hi = float(np.min(eta - 1.96 * se)), float(np.max(eta + 1.96 * se))
    pad = 0.05 * (hi - lo or 1)
    X, Y, p = _axes(0, len(eta), lo - pad, hi + pad)
    p.append(f'<line x1="{X(0):.1f}" x2="{X(len(eta)):.1f}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="#9aa5b5" '
             f'stroke-dasharray="3 3"/>')
    sw = max(0.6, min(3, 400 / max(len(eta), 1)))
    for i, (e, s) in enumerate(zip(eta, se)):
        x = X(i + 0.5)
        col = "#c0392b" if (e - 1.96 * s > 0 or e + 1.96 * s < 0) else "#9cc3ea"
        p.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(e - 1.96 * s):.1f}" y2="{Y(e + 1.96 * s):.1f}" '
                 f'stroke="{col}" stroke-width="{sw:.1f}"/>')
    pts = " ".join(f"{X(i + 0.5):.1f},{Y(e):.1f}" for i, e in enumerate(eta))
    p.append(f'<polyline points="{pts}" fill="none" stroke="#123a7a" stroke-width="1.4"/>')
    n_sig = int(np.sum((eta - 1.96 * se > 0) | (eta + 1.96 * se < 0)))
    return _frame("Area effects (survey areas), sorted", "".join(p),
                  f"{len(eta)} areas; {n_sig} with an interval that excludes 0 (red). Many red bars: add area-level "
                  "covariates.")


def pred_actual_svg(yhat, y, max_points: int = 2500) -> str:
    yhat, y = np.asarray(yhat, float), np.asarray(y, float)
    ok = np.isfinite(yhat) & np.isfinite(y)
    yhat, y = yhat[ok], y[ok]
    if yhat.size > max_points:
        idx = np.random.default_rng(1).choice(yhat.size, max_points, replace=False)
        yhat, y = yhat[idx], y[idx]
    lo, hi = float(min(yhat.min(), y.min())), float(max(yhat.max(), y.max()))
    pad = 0.03 * (hi - lo or 1)
    X, Y, p = _axes(lo - pad, hi + pad, lo - pad, hi + pad)
    p.append(f'<line x1="{X(lo):.1f}" y1="{Y(lo):.1f}" x2="{X(hi):.1f}" y2="{Y(hi):.1f}" stroke="#9aa5b5" '
             f'stroke-dasharray="4 3"/>')
    p += [f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="1.6" fill="#123a7a" fill-opacity=".35"/>' for a, b in zip(yhat, y)]
    return _frame("Predicted (x) vs actual (y) welfare, model scale", "".join(p),
                  "Points should scatter evenly around the dashed line at every level of the prediction.")


def dist_svg(x, title: str) -> str:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if x.size < 3 or x.std() == 0:
        return _frame(title, "", "Not enough values.")
    z = (x - x.mean()) / x.std()
    edges = np.linspace(-4, 4, 33)
    cnt, _ = np.histogram(np.clip(z, -4, 4), edges)
    dens = cnt / (z.size * (edges[1] - edges[0]))
    ymax = max(float(dens.max()), 0.42) * 1.1
    X, Y, p = _axes(-4, 4, 0, ymax)
    for c, a, b in zip(dens, edges[:-1], edges[1:]):
        p.append(f'<rect x="{X(a):.1f}" y="{Y(c):.1f}" width="{X(b) - X(a) - 1:.1f}" height="{Y(0) - Y(c):.1f}" '
                 f'fill="#9cc3ea"/>')
    g = np.linspace(-4, 4, 120)
    pdf = np.exp(-g ** 2 / 2) / math.sqrt(2 * math.pi)
    p.append('<polyline points="' + " ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in zip(g, pdf))
             + '" fill="none" stroke="#123a7a" stroke-width="1.6"/>')
    m = moments(x)
    return _frame(title, "".join(p), f"Standardised; normal curve in blue. Skewness {m['skew']:.2f}, "
                                     f"excess kurtosis {m['kurt']:.2f} (both 0 if normal).")


def hetero_svg(yhat, eps, bins: int = 10) -> str:
    yhat, eps = np.asarray(yhat, float), np.asarray(eps, float)
    ok = np.isfinite(yhat) & np.isfinite(eps)
    yhat, e2 = yhat[ok], eps[ok] ** 2
    q = np.quantile(yhat, np.linspace(0, 1, bins + 1))
    k = np.clip(np.searchsorted(q, yhat, side="right") - 1, 0, bins - 1)
    m = np.array([e2[k == i].mean() if np.any(k == i) else np.nan for i in range(bins)])
    ymax = float(np.nanmax(m)) * 1.15 or 1
    X, Y, p = _axes(0, bins, 0, ymax, xticks=False)
    for i in range(bins):
        p.append(f'<text x="{X(i + 0.5):.1f}" y="{H-40+12}" font-size="9" text-anchor="middle" fill="#5f6b7a">{i + 1}</text>')
    for i, v in enumerate(m):
        if np.isfinite(v):
            p.append(f'<rect x="{X(i) + 2:.1f}" y="{Y(v):.1f}" width="{X(1) - X(0) - 4:.1f}" height="{Y(0) - Y(v):.1f}" '
                     f'fill="#25b5e6"/>')
    overall = float(e2.mean())
    p.append(f'<line x1="{X(0):.1f}" x2="{X(bins):.1f}" y1="{Y(overall):.1f}" y2="{Y(overall):.1f}" stroke="#123a7a" '
             f'stroke-dasharray="4 3"/>')
    ratio = float(np.nanmax(m) / np.nanmin(m)) if np.nanmin(m) > 0 else np.nan
    return _frame("Mean squared household error by decile of the prediction", "".join(p),
                  f"Deciles 1 (low) to 10 (high). Largest / smallest = {ratio:.1f}; far from 1 means heteroskedasticity.")


def hints(d: dict, cfg) -> List[str]:
    """Plain-language reading of the diagnostics."""
    out = []
    me, mh = moments(d["eta"]), moments(d["eps"])
    if abs(mh["skew"]) > 0.5 or mh["kurt"] > 1.5:
        tip = ("try Box-Cox or log-shift in step 3" if cfg.transform in ("none", "log") else
               "consider ELL with non-normal errors, or other covariates")
        out.append(f"Household errors are not close to normal (skewness {mh['skew']:.2f}, excess kurtosis "
                   f"{mh['kurt']:.2f}): {tip}. Poverty estimates rely on the error distribution.")
    if me["n"] >= 30 and (abs(me["skew"]) > 0.8 or me["kurt"] > 2):
        out.append(f"Area effects are not close to normal (skewness {me['skew']:.2f}, excess kurtosis "
                   f"{me['kurt']:.2f}): look for outlying areas and area-level covariates.")
    ratio = d.get("hetero_ratio", np.nan)
    if np.isfinite(ratio) and ratio > 2 and not (cfg.zvar or cfg.yhat or cfg.yhat2):
        out.append(f"The household error variance changes with the prediction (ratio {ratio:.1f}) and there is no "
                   "alpha model: add one, or use 'Select covariates'.")
    return out


def hetero_ratio(yhat, eps, bins: int = 10) -> float:
    yhat, eps = np.asarray(yhat, float), np.asarray(eps, float)
    ok = np.isfinite(yhat) & np.isfinite(eps)
    yhat, e2 = yhat[ok], eps[ok] ** 2
    q = np.quantile(yhat, np.linspace(0, 1, bins + 1))
    k = np.clip(np.searchsorted(q, yhat, side="right") - 1, 0, bins - 1)
    m = np.array([e2[k == i].mean() for i in range(bins) if np.any(k == i)])
    return float(m.max() / m.min()) if m.size and m.min() > 0 else np.nan
