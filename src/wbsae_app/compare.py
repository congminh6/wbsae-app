"""Survey vs census comparison of covariates (PovMap's "Checker").

For each covariate: weighted survey and census means, the standardised mean difference, a
distance between the two distributions (Kolmogorov-Smirnov for continuous variables, the largest
difference in category shares for categorical ones), tail percentiles, and the share of census
rows outside the survey's range (which can give outlier predictions). Optionally by domain
(area code with its last digits dropped), because a national match can hide regional mismatches.

Survey rows are weighted by the sampling weight; census rows by the expansion factor when the
census is a sample. Both are household (row) weights: the comparison is about how the variable is
measured, not about people.
"""
from __future__ import annotations

import html
from statistics import NormalDist
from typing import List, Optional

import numpy as np
import pandas as pd

CAT_MAX = 15          # integer variables with at most this many values are treated as categorical
THRESH = {"std_diff": 0.2, "ks": 0.10, "share_diff": 0.05, "outside": 0.01}


def kind(s: pd.Series) -> str:
    v = s.dropna()
    if v.empty:
        return "empty"
    u = np.unique(v)
    if len(u) == 2 and set(u) <= {0, 1}:
        return "binary"
    if len(u) <= CAT_MAX and np.allclose(u, np.round(u)):
        return "categorical"
    return "continuous"


def _w(df, col):
    return df[col].astype(float).to_numpy() if col else np.ones(len(df))


def wmean(x, w):
    ok = np.isfinite(x) & np.isfinite(w)
    return float(np.sum(x[ok] * w[ok]) / np.sum(w[ok])) if ok.any() else np.nan


def wquantile(x, w, q):
    ok = np.isfinite(x) & np.isfinite(w)
    x, w = x[ok], w[ok]
    if x.size == 0:
        return np.full(len(q), np.nan)
    o = np.lexsort((w, x))
    x, w = x[o], w[o]
    c = np.cumsum(w) / w.sum()
    return np.interp(q, c, x)


def wks(x1, w1, x2, w2) -> float:
    """Largest distance between two weighted empirical CDFs."""
    a = np.isfinite(x1) & np.isfinite(w1)
    b = np.isfinite(x2) & np.isfinite(w2)
    x1, w1, x2, w2 = x1[a], w1[a], x2[b], w2[b]
    if x1.size == 0 or x2.size == 0:
        return np.nan
    grid = np.unique(np.concatenate([x1, x2]))

    def ecdf(x, w):
        o = np.argsort(x)
        cx, cw = x[o], np.cumsum(w[o]) / w.sum()
        i = np.searchsorted(cx, grid, side="right") - 1
        return np.where(i >= 0, cw[np.clip(i, 0, None)], 0.0)
    return float(np.max(np.abs(ecdf(x1, w1) - ecdf(x2, w2))))


def shares(x, w) -> pd.Series:
    ok = np.isfinite(x) & np.isfinite(w)
    s = pd.Series(w[ok]).groupby(x[ok]).sum()
    return s / s.sum()


def cluster_se(x, w, clusters) -> float:
    """Standard error of a weighted mean with clustered sampling (linearization, clusters drawn with
    replacement); the survey's PSUs, or its areas, are the clusters."""
    ok = np.isfinite(x) & np.isfinite(w)
    x, w, g = x[ok], w[ok], clusters[ok]
    if x.size < 2:
        return np.nan
    m = np.sum(w * x) / np.sum(w)
    tot = pd.Series(w * (x - m)).groupby(g).sum().to_numpy()
    k = tot.size
    if k < 2:
        return np.nan
    return float(np.sqrt(k / (k - 1) * np.sum(tot ** 2)) / np.sum(w))


def compare_one(xs, ws, xc, wc, clusters=None, k: Optional[str] = None, national: bool = True) -> dict:
    """Survey (xs, ws) vs census (xc, wc) for one variable; `clusters` = survey area codes."""
    k = k or kind(pd.Series(np.concatenate([xs[np.isfinite(xs)], xc[np.isfinite(xc)]])))
    g = clusters if clusters is not None else np.arange(xs.size)
    ms, mc = wmean(xs, ws), wmean(xc, wc)
    ok = np.isfinite(xs) & np.isfinite(ws)
    sd = float(np.sqrt(np.sum(ws[ok] * (xs[ok] - ms) ** 2) / np.sum(ws[ok]))) if ok.sum() > 1 else np.nan
    n_eff = float(np.sum(ws[ok]) ** 2 / np.sum(ws[ok] ** 2)) if ok.any() else 0.0   # Kish effective size
    se = cluster_se(xs, ws, g)
    # design effect of the clustering, used for the distribution test
    deff = (se / (sd / np.sqrt(n_eff))) ** 2 if sd and np.isfinite(se) and n_eff > 1 and sd > 0 else 1.0
    out = {"kind": k, "n_eff": n_eff / max(deff, 1.0), "mean_survey": ms, "mean_census": mc,
           "std_diff": abs(ms - mc) / sd if sd and sd > 0 else np.nan,
           # Lao poverty map (do-file 4.0): |census - survey| / census x 100; explodes for rare variables
           "pct_diff": 100 * abs(mc - ms) / abs(mc) if mc and np.isfinite(mc) else np.nan,
           # is the difference larger than survey sampling error alone would give?
           "z": abs(ms - mc) / se if np.isfinite(se) and se > 0 else np.nan,
           "missing_survey": float(np.mean(~np.isfinite(xs))), "missing_census": float(np.mean(~np.isfinite(xc)))}
    if k == "continuous":
        qs, qc = wquantile(xs, ws, [0.01, 0.5, 0.99]), wquantile(xc, wc, [0.01, 0.5, 0.99])
        out.update(ks=wks(xs, ws, xc, wc), share_diff=np.nan, p1_survey=qs[0], p50_survey=qs[1], p99_survey=qs[2],
                   p1_census=qc[0], p50_census=qc[1], p99_census=qc[2])
        lo, hi = np.nanmin(xs), np.nanmax(xs)
        okc = np.isfinite(xc)
        out["outside"] = (float(np.sum(wc[okc] * ((xc[okc] < lo) | (xc[okc] > hi))) / np.sum(wc[okc]))
                          if okc.any() and national else np.nan)
    else:
        s1, s2 = shares(xs, ws), shares(xc, wc)
        idx = s1.index.union(s2.index)
        d = (s1.reindex(idx, fill_value=0) - s2.reindex(idx, fill_value=0)).abs()
        new = set(s2.index) - set(s1.index)
        if len(d):
            c = d.idxmax()
            sec = cluster_se(np.where(np.isfinite(xs), (xs == c).astype(float), np.nan), ws, g)
            out["z_share"] = float(d.max()) / sec if np.isfinite(sec) and sec > 0 else np.inf
        out.update(ks=np.nan, share_diff=float(d.max()) if len(d) else np.nan, n_cat=int(len(d)),
                   outside=(float(s2.reindex(list(new)).sum()) if new else 0.0) if national else np.nan)
    out["flags"] = flags(out)
    return out


def flags(r: dict) -> List[str]:
    """A difference is flagged when it is large AND larger than survey sampling error explains (|z| > 2.58)."""
    f = []
    noise = lambda key, crit=2.58: np.isfinite(r.get(key, np.nan)) and r[key] > crit  # noqa: E731
    if np.isfinite(r.get("std_diff", np.nan)) and r["std_diff"] > THRESH["std_diff"] and noise("z"):
        f.append("mean")
    # largest of n_cat share differences: 1% test with a Bonferroni correction for the categories
    zc = NormalDist().inv_cdf(1 - 0.005 / max(r.get("n_cat", 1) - 1, 1))
    if r["kind"] == "continuous" and np.isfinite(r.get("ks", np.nan)):
        crit = 1.63 / np.sqrt(max(r.get("n_eff", 1.0), 1.0))       # KS 1% critical value (census ~ population)
        if r["ks"] > max(THRESH["ks"], crit):
            f.append("distribution")
    if (r["kind"] != "continuous" and np.isfinite(r.get("share_diff", np.nan))
            and r["share_diff"] > THRESH["share_diff"] and noise("z_share", zc)):
        f.append("shares")
    if np.isfinite(r.get("outside", np.nan)) and r["outside"] > THRESH["outside"]:
        f.append("outside survey range")
    return f


def clusters_of(cfg, svy: pd.DataFrame) -> np.ndarray:
    """Survey clusters for standard errors: the PSU when given, else the area (PSUs nested in areas)."""
    col = getattr(cfg, "survey_cluster", None) if getattr(cfg, "survey_cluster", None) in svy else cfg.area
    return svy[col].astype(float).to_numpy()


def compare(cfg, svy: pd.DataFrame, cen: pd.DataFrame, variables: List[str],
            domain_level: Optional[int] = None) -> pd.DataFrame:
    """One row per variable (national), or per variable and domain when domain_level is given."""
    ws_all, wc_all = _w(svy, cfg.survey_weight), _w(cen, cfg.census_weight)
    area_s = clusters_of(cfg, svy)
    if domain_level is not None:
        ds = np.floor(svy[cfg.area].astype(float).to_numpy() / 10 ** domain_level)
        dc = np.floor(cen[cfg.area].astype(float).to_numpy() / 10 ** domain_level)
        survey_groups = pd.Series(ds).groupby(ds).indices
        census_groups = pd.Series(dc).groupby(dc).indices
        domains = [(d, idx, census_groups[d]) for d, idx in survey_groups.items()
                   if np.isfinite(d) and d in census_groups and len(idx) >= 2 and len(census_groups[d]) >= 2]
    rows = []
    for v in variables:
        if v not in svy.columns or v not in cen.columns:
            continue
        xs, xc = svy[v].astype(float).to_numpy(), cen[v].astype(float).to_numpy()
        k = kind(pd.Series(np.concatenate([xs[np.isfinite(xs)], xc[np.isfinite(xc)]])))
        if domain_level is None:
            rows.append({"variable": v, "domain": "All", **compare_one(xs, ws_all, xc, wc_all, area_s, k)})
            continue
        for d, si, ci in domains:
            rows.append({"variable": v, "domain": int(d), "n_survey": len(si),
                         **compare_one(xs[si], ws_all[si], xc[ci], wc_all[ci], area_s[si], k,
                                                                     national=False)})
    return pd.DataFrame(rows)


def domain_summary(by_domain: pd.DataFrame) -> pd.DataFrame:
    """Per variable: number of domains and how many are flagged, and the worst domain."""
    if by_domain.empty:
        return pd.DataFrame(columns=["variable", "domains", "domains_flagged", "worst_domain", "worst_std_diff"])
    out = []
    for v, g in by_domain.groupby("variable", sort=False):
        nf = int((g["flags"].str.len() > 0).sum())
        w = g.loc[g["std_diff"].fillna(-1).idxmax()]
        out.append({"variable": v, "domains": len(g), "domains_flagged": nf, "worst_domain": w["domain"],
                    "worst_std_diff": w["std_diff"]})
    return pd.DataFrame(out)


def cdf_svg(cfg, svy, cen, var: str, domain_level: Optional[int] = None, domain=None) -> str:
    """Survey vs census: weighted CDFs (continuous) or category shares (categorical), as SVG."""
    ws, wc = _w(svy, cfg.survey_weight), _w(cen, cfg.census_weight)
    xs, xc = svy[var].astype(float).to_numpy(), cen[var].astype(float).to_numpy()
    if domain is not None and domain_level is not None:
        ms = np.floor(svy[cfg.area].astype(float).to_numpy() / 10 ** domain_level) == domain
        mc = np.floor(cen[cfg.area].astype(float).to_numpy() / 10 ** domain_level) == domain
        xs, ws, xc, wc = xs[ms], ws[ms], xc[mc], wc[mc]
    W, H, L, R, T, B = 640, 260, 50, 120, 20, 35
    k = kind(pd.Series(np.concatenate([xs[np.isfinite(xs)], xc[np.isfinite(xc)]])))
    col = {"Survey": "#123a7a", "Census": "#25b5e6"}
    parts = [f'<text x="{L}" y="13" font-size="12" font-weight="600" fill="#1c2530">{html.escape(var)}'
             f'{" – domain " + str(domain) if domain is not None else ""}</text>']
    if k == "continuous":
        lo = float(np.nanmin(np.concatenate([xs, xc])))
        hi = float(np.nanmax(np.concatenate([xs, xc])))
        hi = hi if hi > lo else lo + 1
        X = lambda v: L + (W - L - R) * (v - lo) / (hi - lo)  # noqa: E731
        Y = lambda p: T + (H - T - B) * (1 - p)  # noqa: E731
        for name, x, w in (("Survey", xs, ws), ("Census", xc, wc)):
            ok = np.isfinite(x) & np.isfinite(w)
            o = np.argsort(x[ok])
            cx, cw = x[ok][o], np.cumsum(w[ok][o]) / w[ok].sum()
            if cx.size > 600:   # thin long vectors for drawing
                idx = np.unique(np.linspace(0, cx.size - 1, 600).astype(int))
                cx, cw = cx[idx], cw[idx]
            pts = " ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in zip(cx, cw))
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{col[name]}" stroke-width="2"/>')
        for p in (0, 0.5, 1):
            parts.append(f'<text x="{L-6}" y="{Y(p)+4:.0f}" font-size="10" text-anchor="end" fill="#5f6b7a">{p:.1f}</text>')
        for v in (lo, (lo + hi) / 2, hi):
            parts.append(f'<text x="{X(v):.0f}" y="{H-B+15}" font-size="10" text-anchor="middle" fill="#5f6b7a">{v:,.3g}</text>')
        parts.append(f'<text x="{L}" y="{H-4}" font-size="10" fill="#5f6b7a">Cumulative distribution (weighted)</text>')
    else:
        s1, s2 = shares(xs, ws), shares(xc, wc)
        cats = sorted(set(s1.index) | set(s2.index))
        bw = (W - L - R) / max(len(cats), 1)
        mx = max(float(s1.max() if len(s1) else 0), float(s2.max() if len(s2) else 0), 0.01)
        Y = lambda p: T + (H - T - B) * (1 - p / mx)  # noqa: E731
        for i, c in enumerate(cats):
            for j, (name, s) in enumerate((("Survey", s1), ("Census", s2))):
                v = float(s.get(c, 0.0))
                x = L + i * bw + bw * (0.15 + 0.35 * j)
                parts.append(f'<rect x="{x:.1f}" y="{Y(v):.1f}" width="{bw*0.33:.1f}" height="{Y(0)-Y(v):.1f}" '
                             f'fill="{col[name]}"><title>{name} {c:g}: {100*v:.1f}%</title></rect>')
            parts.append(f'<text x="{L + (i + 0.5) * bw:.0f}" y="{H-B+15}" font-size="10" text-anchor="middle" '
                         f'fill="#5f6b7a">{c:g}</text>')
        parts.append(f'<text x="{L}" y="{H-4}" font-size="10" fill="#5f6b7a">Share of rows by value (weighted)</text>')
    for i, (name, c) in enumerate(col.items()):
        y = 40 + i * 20
        parts.append(f'<rect x="{W-R+15}" y="{y}" width="14" height="4" fill="{c}"/>'
                     f'<text x="{W-R+35}" y="{y+5}" font-size="11" fill="#333">{name}</text>')
    return f'<svg viewBox="0 0 {W} {H}" width="100%" style="max-width:{W}px" role="img">{"".join(parts)}</svg>'
