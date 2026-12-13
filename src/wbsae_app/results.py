"""Reading a finished run: aggregation levels, indicator columns, headline numbers, interval chart."""
from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

NAMES = {"fgt0": "Poverty headcount", "fgt1": "Poverty gap", "fgt2": "Poverty severity", "gini": "Gini",
         "ge0": "GE(0)", "ge1": "GE(1)", "ge2": "GE(2)"}
SHARE = {"fgt0", "fgt1", "fgt2"}


def load(run_dir) -> pd.DataFrame:
    est = pd.read_csv(Path(run_dir) / "estimates.csv")
    d = est["Unit"].astype("int64").astype(str).str.len()
    est.insert(0, "level", d.max() - d)          # digits dropped from the area code (0 = areas)
    return est


def indicator_columns(est: pd.DataFrame) -> Dict[str, str]:
    """{column: readable label} for every estimate column (Mean and avg_*)."""
    out = {}
    if "Mean" in est:
        out["Mean"] = "Mean welfare"
    for c in est.columns:
        m = re.fullmatch(r"(avg|bm)_(fgt[012]|gini|ge[012])(?:_(.+))?", c)
        if m:
            line = f", line {m.group(3).replace('_', '.')}" if m.group(3) else ""
            out[c] = NAMES[m.group(2)] + line + (" (benchmarked)" if m.group(1) == "bm" else "")
    if "bm_Mean" in est:
        out["bm_Mean"] = "Mean welfare (benchmarked)"
    return out


def number_poor(est: pd.DataFrame, col: str) -> pd.Series:
    """Number of people: the poverty headcount rate times the population (nIndividuals)."""
    return est[col] * est["nIndividuals"]


def is_share(col: str) -> bool:
    m = re.fullmatch(r"(?:avg|bm)_(fgt[012])(?:_.+)?", col)
    return bool(m)


def se(est: pd.DataFrame, col: str) -> Optional[pd.Series]:
    """Standard error (root MSE for EB methods, simulation SE for ELL)."""
    if f"mse_{col}" in est:
        return np.sqrt(est[f"mse_{col}"].clip(lower=0))
    if col == "Mean" and "StdErr" in est:
        return est["StdErr"]
    if f"se_{col}" in est:
        return est[f"se_{col}"]
    return None


def headline(est: pd.DataFrame, col: str) -> dict:
    """Population-weighted average of the finest-level estimates, count and median CV."""
    fine = est[est["level"] == est["level"].min()]
    w = fine["nIndividuals"]
    s = se(fine, col)
    cv = (s / fine[col].where(fine[col] != 0)).median() if s is not None else np.nan
    return {"value": float((fine[col] * w).sum() / w.sum()), "areas": int(len(fine)), "median_cv": float(cv),
            "population": float(w.sum())}


def fmt(v: float, share: bool) -> str:
    if v is None or not np.isfinite(v):
        return "–"
    return f"{100 * v:.1f}%" if share else f"{v:,.2f}" if abs(v) < 1000 else f"{v:,.0f}"


def caterpillar_svg(est: pd.DataFrame, col: str, level: int, label: str) -> str:
    """Area estimates sorted, with 95% intervals (estimate +/- 1.96 SE)."""
    d = est[est["level"] == level].copy()
    if d.empty:
        return "<p>No estimates at this level.</p>"
    s = se(d, col)
    d["lo"] = d[col] - 1.96 * s if s is not None else d[col]
    d["hi"] = d[col] + 1.96 * s if s is not None else d[col]
    d = d.sort_values(col).reset_index(drop=True)
    share = is_share(col)
    if share:
        d[["lo", "hi"]] = d[["lo", "hi"]].clip(0, 1)
    W, H, L, R, T, B = 1000, 300, 60, 15, 15, 30
    lo, hi = float(d["lo"].min()), float(d["hi"].max())
    if hi <= lo:
        hi = lo + 1
    pad = 0.04 * (hi - lo)
    lo, hi = lo - pad, hi + pad
    if share:
        lo, hi = max(lo, 0.0), min(hi, 1.0)
    n = len(d)
    X = lambda i: L + (W - L - R) * (i + 0.5) / n  # noqa: E731
    Y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))  # noqa: E731
    sw = max(0.6, min(3.0, 600 / n))
    parts = []
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        y = Y(v)
        parts.append(f'<line x1="{L}" x2="{W-R}" y1="{y:.1f}" y2="{y:.1f}" stroke="#e3e8f0"/>'
                     f'<text x="{L-6}" y="{y+4:.1f}" font-size="11" text-anchor="end" fill="#5f6b7a">'
                     f'{html.escape(fmt(v, share))}</text>')
    for i, r in d.iterrows():
        x = X(i)
        parts.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(r.lo):.1f}" y2="{Y(r.hi):.1f}" stroke="#9cc3ea" '
                     f'stroke-width="{sw:.1f}"><title>Unit {int(r.Unit)}: {fmt(r[col], share)} '
                     f'[{fmt(r.lo, share)}, {fmt(r.hi, share)}]</title></line>')
    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(d[col]))
    parts.append(f'<polyline points="{pts}" fill="none" stroke="#123a7a" stroke-width="1.6"/>')
    parts.append(f'<text x="{L}" y="{H-8}" font-size="11" fill="#5f6b7a">{n} units, sorted by the estimate. '
                 f'Bars: 95% intervals (estimate ± 1.96 × root MSE). Hover for values.</text>')
    return (f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="{html.escape(label)}">'
            + "".join(parts) + "</svg>")


def levels(est: pd.DataFrame) -> List[int]:
    return sorted(est["level"].unique().tolist())


def sampled_units(cfg, level: int) -> set:
    """Units at `level` with at least one survey area (the others rely on the model alone)."""
    from .data import load_survey
    a = load_survey(cfg)[cfg.area].dropna().astype("int64").unique()
    return {int(x) // 10 ** level for x in a}


def map_svg(est: pd.DataFrame, cfg, col: str, level: int, measure: str = "estimate",
            method: str = "quantile", mark_oos: bool = True, label: str = "") -> Tuple[str, dict]:
    """Choropleth of `col` at `level`, and the match report. Raises ValueError when it cannot be drawn."""
    from . import geo
    if not (cfg.boundary_path and cfg.boundary_id):
        raise ValueError("no boundary file: add one in step 1 and choose its area code column in step 2")
    if level < cfg.boundary_level:
        raise ValueError(f"the boundaries are at level {cfg.boundary_level}: estimates at level {level} are finer")
    feats = geo.read_boundaries(cfg.boundary_path)
    if cfg.boundary_id not in feats[0].props:
        raise ValueError(f"column '{cfg.boundary_id}' is not in the boundary file")
    d = est[est["level"] == level]
    s = se(d, col)
    share = is_share(col)
    units = d["Unit"].astype("int64").to_numpy()
    point = d[col].to_numpy(dtype=float)
    cv = (s / d[col].where(d[col] != 0)).to_numpy(dtype=float) if s is not None else np.full(len(d), np.nan)
    if measure == "cv":
        values = {int(u): float(v) for u, v in zip(units, cv) if np.isfinite(v)}
        f = lambda v: f"{100 * v:.0f}%"  # noqa: E731
    elif measure == "number":
        if not share:
            raise ValueError("the number of people is shown for poverty measures")
        npl = point * d["nIndividuals"].to_numpy(dtype=float)
        values = {int(u): float(v) for u, v in zip(units, npl)}
        f = lambda v: f"{v:,.0f}"  # noqa: E731
    else:
        values = {int(u): float(v) for u, v in zip(units, point)}
        f = lambda v: fmt(v, share)  # noqa: E731
    tips = {}
    for i, u in enumerate(units):
        t = f"Unit {u}: {fmt(point[i], share)}"
        if s is not None:
            lo, hi = point[i] - 1.96 * s.iloc[i], point[i] + 1.96 * s.iloc[i]
            if share:
                lo, hi = max(lo, 0.0), min(hi, 1.0)
            t += f"  [{fmt(lo, share)}, {fmt(hi, share)}]"
        if np.isfinite(cv[i]):
            t += f"  CV {100 * cv[i]:.0f}%"
        tips[int(u)] = t
    oos = None
    if mark_oos:
        try:
            oos = set(int(u) for u in units) - sampled_units(cfg, level)
        except Exception:  # noqa: BLE001
            oos = None
    m = geo.match(feats, cfg.boundary_id, cfg.boundary_level, level, units)
    title = (label or col) + {"cv": " – coefficient of variation", "number": " – number of people"}.get(measure, "")
    svg = geo.choropleth_svg(feats, cfg.boundary_id, cfg.boundary_level, level, values, f, title,
                             measure=measure, method=method, tips=tips, out_of_sample=oos)
    return svg, m


def parse_indicator(col: str):
    """('mean', None, None) or ('fgt', alpha, line) for a results column; None for other indicators."""
    if col in ("Mean", "bm_Mean"):
        return ("mean", None, None)
    m = re.fullmatch(r"(?:avg|bm)_fgt([012])(?:_(.+))?", col)
    if m and m.group(2):
        return ("fgt", int(m.group(1)), float(m.group(2).replace("_", ".")))
    return None


def direct_estimates(cfg, est: pd.DataFrame, col: str, level: int) -> pd.DataFrame:
    """Direct survey estimates (with 95% intervals; PSUs, or else areas, as clusters) next to the model estimates."""
    from .compare import cluster_se, clusters_of
    from .data import load_survey
    spec = parse_indicator(col)
    if spec is None:
        raise ValueError("direct estimates are available for the mean and the poverty (FGT) indicators with a "
                         "fixed poverty line")
    svy = load_survey(cfg)
    y = svy[cfg.welfare].astype(float).to_numpy()
    if cfg.welfare_log:
        y = np.exp(y)
    w = svy[cfg.survey_weight].astype(float).to_numpy() if cfg.survey_weight else np.ones(len(svy))
    if cfg.census_rows == "household" and cfg.survey_hhsize and cfg.survey_hhsize in svy:
        w = w * svy[cfg.survey_hhsize].astype(float).to_numpy()
    if spec[0] == "mean":
        v = y
    else:
        a, z = spec[1], spec[2]
        v = np.where(np.isfinite(y), np.where(y < z, (1 - y / z) ** a, 0.0), np.nan)
    area = svy[cfg.area].astype(float).to_numpy()
    clus = clusters_of(cfg, svy)
    u = np.floor(area / 10 ** level)
    est_units = est.loc[est["level"] == level, "Unit"].unique()
    if len(est_units) == 1:                       # one unit (the nation): sae may number it differently
        u = np.where(np.isfinite(u), float(est_units[0]), u)
    rows = []
    for unit_ in np.unique(u[np.isfinite(u)]):
        k = (u == unit_) & np.isfinite(v) & np.isfinite(w)
        if k.sum() == 0:
            continue
        d = float(np.sum(w[k] * v[k]) / np.sum(w[k]))
        s = cluster_se(v[k], w[k], clus[k])
        rows.append({"Unit": int(unit_), "n_survey": int(k.sum()), "areas_survey": int(len(np.unique(area[k]))),
                     "direct": d, "direct_se": s})
    dr = pd.DataFrame(rows)
    mod = est[est["level"] == level][["Unit", col, "nIndividuals"]].copy()
    msd = se(est[est["level"] == level], col)
    mod["model_se"] = msd.to_numpy() if msd is not None else np.nan
    mod = mod.rename(columns={col: "model"})
    mod["Unit"] = mod["Unit"].astype("int64")
    out = dr.merge(mod, on="Unit", how="inner")
    # a zero SE (e.g. no poor household among the few surveyed) gives no usable interval
    out.loc[out["direct_se"] <= 0, "direct_se"] = np.nan
    for p in ("direct", "model"):
        out[f"{p}_lo"] = out[p] - 1.96 * out[f"{p}_se"]
        out[f"{p}_hi"] = out[p] + 1.96 * out[f"{p}_se"]
        if spec[0] != "mean":                                   # shares: keep the interval within [0, 1]
            out[f"{p}_lo"] = out[f"{p}_lo"].clip(lower=0)
            out[f"{p}_hi"] = out[f"{p}_hi"].clip(upper=1)
    ins = (out["model"] >= out["direct_lo"]) & (out["model"] <= out["direct_hi"])
    out["inside"] = ins.astype(object).where(out["direct_se"].notna(), None)   # None: no direct interval
    return out


def direct_summary(d: pd.DataFrame) -> dict:
    ok = d["direct_se"].notna()
    w = d["nIndividuals"]
    return {"units": int(len(d)), "inside": int(d.loc[ok, "inside"].astype(bool).sum()), "with_ci": int(ok.sum()),
            "corr": float(np.corrcoef(d["direct"], d["model"])[0, 1]) if len(d) > 2 else np.nan,
            "mean_diff": float(((d["model"] - d["direct"]) * w).sum() / w.sum()) if len(d) else np.nan}


def direct_svg(d: pd.DataFrame, share: bool, label: str) -> str:
    """Direct estimate (x, with its 95% interval) against the model estimate (y); 45-degree line."""
    if d.empty:
        return "<p>No survey households at this level.</p>"
    W, H, L, R, T, B = 640, 420, 64, 20, 20, 50
    lo = float(np.nanmin(np.r_[d["direct_lo"].fillna(d["direct"]), d["model"]]))
    hi = float(np.nanmax(np.r_[d["direct_hi"].fillna(d["direct"]), d["model"]]))
    hi = hi if hi > lo else lo + 1
    pad = 0.04 * (hi - lo)
    lo, hi = lo - pad, hi + pad
    if share:
        lo, hi = max(lo, 0.0), min(hi, 1.0)
    X = lambda v: L + (W - L - R) * (v - lo) / (hi - lo)  # noqa: E731
    Y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))  # noqa: E731
    p = [f'<line x1="{X(lo):.1f}" y1="{Y(lo):.1f}" x2="{X(hi):.1f}" y2="{Y(hi):.1f}" stroke="#9aa5b5" '
         f'stroke-dasharray="4 3"/>']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        p.append(f'<text x="{L-6}" y="{Y(v)+4:.1f}" font-size="10" text-anchor="end" fill="#5f6b7a">'
                 f'{html.escape(fmt(v, share))}</text>'
                 f'<text x="{X(v):.1f}" y="{H-B+15}" font-size="10" text-anchor="middle" fill="#5f6b7a">'
                 f'{html.escape(fmt(v, share))}</text>')
    nmax = max(int(d["n_survey"].max()), 1)
    for _, r in d.iterrows():
        col = "#9aa4b0" if r["inside"] is None else ("#123a7a" if r["inside"] else "#c0392b")
        tip = (f"Unit {int(r.Unit)}: direct {fmt(r.direct, share)} [{fmt(r.direct_lo, share)}, {fmt(r.direct_hi, share)}],"
               f" model {fmt(r.model, share)}; {int(r.n_survey)} survey households")
        if np.isfinite(r["direct_se"]):
            p.append(f'<line x1="{X(max(r.direct_lo, lo)):.1f}" x2="{X(min(r.direct_hi, hi)):.1f}" y1="{Y(r.model):.1f}" '
                     f'y2="{Y(r.model):.1f}" stroke="{col}" stroke-opacity=".35" stroke-width="1.5"/>')
        rad = 2.5 + 4 * np.sqrt(r["n_survey"] / nmax)
        p.append(f'<circle cx="{X(r.direct):.1f}" cy="{Y(r.model):.1f}" r="{rad:.1f}" fill="{col}" fill-opacity=".75">'
                 f'<title>{html.escape(tip)}</title></circle>')
    p.append(f'<text x="{(L + W - R) / 2:.0f}" y="{H-12}" font-size="11" text-anchor="middle" fill="#333">'
             f'Direct survey estimate (bars: 95% interval)</text>')
    p.append(f'<text x="14" y="{(T + H - B) / 2:.0f}" font-size="11" text-anchor="middle" fill="#333" '
             f'transform="rotate(-90 14 {(T + H - B) / 2:.0f})">Model estimate</text>')
    return f'<svg viewBox="0 0 {W} {H}" width="100%" style="max-width:{W}px" role="img" aria-label="{html.escape(label)}">' + "".join(p) + "</svg>"


# ---------------------------------------------------------------- survey vs model at the representative level
def rep_levels(cfg, est: pd.DataFrame) -> List[int]:
    """The survey-representative level and the top level (national), when the estimates have them."""
    lv = levels(est)
    out = []
    rep = getattr(cfg, "rep_level", None)
    if rep is not None and int(rep) in lv:
        out.append(int(rep))
    top = max(lv)
    if top not in out and (len(est[est["level"] == top]) <= 3 or not out):
        out.append(top)
    return out


def rep_comparison(cfg, est: pd.DataFrame) -> pd.DataFrame:
    """Direct survey estimates and model estimates (with 95% intervals) of mean welfare and of poverty at the
    survey-representative level and nationally: the model takes its welfare distribution from the survey, so
    the two should agree where the survey is reliable."""
    from .areas import level_label
    rows = []
    for k in rep_levels(cfg, est):
        for c, label in indicator_columns(est).items():
            if parse_indicator(c) is None or c.startswith("bm_"):
                continue
            try:
                d = direct_estimates(cfg, est, c, k)
            except Exception:  # noqa: BLE001
                continue
            d.insert(0, "indicator", label)
            d.insert(0, "column", c)
            d.insert(0, "level_name", level_label(cfg, k, False))
            d.insert(0, "level", k)
            rows.append(d)
    if not rows:
        return pd.DataFrame()
    out = pd.concat(rows, ignore_index=True)
    out["diff"] = out["model"] - out["direct"]
    out["diff_in_se"] = out["diff"] / out["direct_se"]
    return out


def rep_summary(t: pd.DataFrame) -> List[str]:
    """One line per indicator and level: how many units the model puts inside the survey's 95% interval."""
    out = []
    for (lv, ind), g in t.groupby(["level_name", "indicator"], sort=False):
        ok = g["direct_se"].notna()
        ins = int(g.loc[ok, "inside"].astype(bool).sum())
        share = is_share(g["column"].iloc[0])
        f = (lambda v: f"{100 * v:.1f}%") if share else (lambda v: f"{v:,.2f}")
        if len(g) == 1:
            r = g.iloc[0]
            out.append(f"{ind}, {lv}: model {f(r['model'])}, survey {f(r['direct'])}"
                       + (f" (95% interval {f(r['direct_lo'])} to {f(r['direct_hi'])}): "
                          + ("inside" if r["inside"] else "outside") if pd.notna(r["direct_se"]) else "") + ".")
        else:
            wd = (g["diff"] * g["nIndividuals"]).sum() / g["nIndividuals"].sum()
            out.append(f"{ind}, {lv}: model inside the survey's 95% interval in {ins} of {int(ok.sum())} units; "
                       "average difference " + (f"{100 * wd:+.1f} points" if share else f"{wd:+,.2f}") + ".")
    return out


def rep_svg(t: pd.DataFrame, column: str, level: int, label: str) -> str:
    """Direct estimate with its 95% interval (bar) and the model estimate (dot) for each unit."""
    g = t[(t["column"] == column) & (t["level"] == level)].sort_values("direct").reset_index(drop=True)
    if g.empty:
        return ""
    share = is_share(column)
    k = 100 if share else 1
    Wd, rowh, L, R, T = 640, 18, 130, 20, 34
    H = T + rowh * len(g) + 36
    v = np.r_[g["direct_lo"].fillna(g["direct"]), g["direct_hi"].fillna(g["direct"]), g["model"]] * k
    lo, hi = float(np.nanmin(v)), float(np.nanmax(v))
    pad = 0.05 * (hi - lo or 1)
    lo, hi = lo - pad, hi + pad
    X = lambda x: L + (Wd - L - R) * (x - lo) / (hi - lo)  # noqa: E731
    p = [f'<text x="8" y="16" font-size="12" font-weight="600" fill="#1c2530">{html.escape(label)}: survey '
         f'(bar: 95% interval) and model (dot)</text>']
    for i in range(5):
        x = lo + (hi - lo) * i / 4
        p.append(f'<line x1="{X(x):.1f}" x2="{X(x):.1f}" y1="{T-6}" y2="{H-30}" stroke="#eef1f6"/>'
                 f'<text x="{X(x):.1f}" y="{H-18}" font-size="9" text-anchor="middle" fill="#5f6b7a">{x:.3g}</text>')
    for i, r in g.iterrows():
        y = T + rowh * i + rowh / 2
        name = html.escape(str(int(r["Unit"])))
        p.append(f'<text x="{L-8}" y="{y+3:.1f}" font-size="10" text-anchor="end" fill="#1c2530">{name}</text>')
        if pd.notna(r["direct_se"]):
            p.append(f'<line x1="{X(r["direct_lo"]*k):.1f}" x2="{X(r["direct_hi"]*k):.1f}" y1="{y:.1f}" y2="{y:.1f}" '
                     'stroke="#9cc3ea" stroke-width="5" stroke-linecap="round"/>')
        p.append(f'<line x1="{X(r["direct"]*k):.1f}" x2="{X(r["direct"]*k):.1f}" y1="{y-5:.1f}" y2="{y+5:.1f}" '
                 'stroke="#2c6fbb" stroke-width="2"/>')
        col = "#123a7a" if (r["inside"] is None or r["inside"]) else "#c0392b"
        p.append(f'<circle cx="{X(r["model"]*k):.1f}" cy="{y:.1f}" r="4" fill="{col}"/>')
    p.append(f'<text x="8" y="{H-4}" font-size="10" fill="#5f6b7a">Red dot: model outside the survey\'s 95% '
             f'interval.{" Percent." if share else ""}</text>')
    return (f'<svg viewBox="0 0 {Wd} {H}" width="100%" style="max-width:{Wd}px" role="img" '
            f'font-family="system-ui,sans-serif">{"".join(p)}</svg>')
