"""Compare finished runs of the same exercise with different settings (model, covariates, method ...)."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

LETTERS = "ABCDEFGH"


def list_runs(root) -> List[dict]:
    """Finished runs under `root`, newest first."""
    from .config import RunConfig
    from .methods import METHODS
    out = []
    root = Path(root)
    if not root.exists():
        return out
    for d in sorted(root.iterdir(), reverse=True):
        if not (d / "estimates.csv").exists() or not (d / "config.yml").exists():
            continue
        try:
            cfg = RunConfig.load(d / "config.yml")
        except Exception:  # noqa: BLE001
            continue
        when = d.name[:13]
        when = f"{when[:4]}-{when[4:6]}-{when[6:8]} {when[9:11]}:{when[11:13]}" if when[:8].isdigit() else d.name
        m = METHODS.get(cfg.method)
        out.append({"dir": str(d), "when": when, "title": cfg.title, "method": m.label if m else cfg.method,
                    "k": len(cfg.covariates), "survey": cfg.survey_path, "census": cfg.census_path,
                    "label": f"{when} · {cfg.title or d.name} · {cfg.method} · {len(cfg.covariates)} covariates"})
    return out


def load(run_dir) -> dict:
    from . import results
    from .config import RunConfig
    d = Path(run_dir)
    model = None
    if (d / "model.json").exists():
        try:
            model = json.loads((d / "model.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            model = None
    return {"dir": str(d), "name": d.name, "cfg": RunConfig.load(d / "config.yml"), "est": results.load(d),
            "model": model}


def same_data(runs: List[dict]) -> bool:
    return len({(r["cfg"].survey_path, r["cfg"].census_path) for r in runs}) == 1


SETTINGS = [("Models", "models"), ("Method", "method"), ("Welfare in logs", "welfare_log"), ("Transformation", "transform"), ("Welfare", "welfare"),
            ("Covariates", "covariates"), ("Area means", "area_means"), ("Area means level", "area_means_level"),
            ("Alpha model", "zvar"), ("Alpha x prediction", "yhat"), ("Alpha x squared prediction", "yhat2"),
            ("Sampling weight", "survey_weight"), ("Survey clusters", "survey_cluster"),
            ("Census expansion factor", "census_weight"), ("Indicators", "indicators"), ("Poverty lines", "plines"),
            ("Aggregation levels", "aggids"), ("Monte Carlo", "mcrep"), ("Bootstrap", "bsrep"),
            ("Benchmarking level", "benchmark_level"), ("Seed", "seed"), ("Survey file", "survey_path"),
            ("Census file", "census_path")]


def models_text(cfg) -> str:
    from .groups import is_grouped
    if not is_grouped(cfg):
        return "one national model"
    return f"{len(cfg.models)} models: " + "; ".join(
        f"{m['name']} ({len(m.get('covariates', []))} covariates, {m.get('transform', 'none')})" for m in cfg.models)


def _show(v) -> str:
    if isinstance(v, (list, tuple)):
        return ", ".join(map(str, v)) or "–"
    return "–" if v in (None, "") else str(v)


def settings_diff(runs: List[dict]) -> pd.DataFrame:
    """Settings that differ between the runs; covariates shown as added/removed relative to run A."""
    rows = []
    for label, key in SETTINGS:
        vals = [models_text(r["cfg"]) if key == "models" else getattr(r["cfg"], key, None) for r in runs]
        if all(_show(v) == _show(vals[0]) for v in vals):
            continue
        if key == "covariates":
            a = list(vals[0])
            cells = [_show(a)] + [
                "; ".join(x for x in (("+ " + ", ".join(c for c in v if c not in a)) if any(c not in a for c in v)
                                      else "", ("− " + ", ".join(c for c in a if c not in v))
                                      if any(c not in v for c in a) else "") if x) or "same"
                for v in vals[1:]]
        else:
            cells = [_show(v) for v in vals]
        rows.append([label] + cells)
    cols = ["Setting"] + [f"{LETTERS[i]}" for i in range(len(runs))]
    return pd.DataFrame(rows, columns=cols)


MODEL_ROWS = [("R²", "r2", "{:.3f}"), ("Area share of residual variance", "area_share", "{:.1%}"),
              ("σ² area effects", "sigma_eta2", "{:.4f}"), ("σ² household errors", "sigma_eps2", "{:.4f}"),
              ("Covariates", "k", "{:d}"), ("Households in the model", "n", "{:,d}"), ("Areas in the survey", "n_areas", "{:d}"),
              ("Area effects: skewness", "eta_skew", "{:.2f}"), ("Area effects: excess kurtosis", "eta_kurt", "{:.2f}"),
              ("Household errors: skewness", "eps_skew", "{:.2f}"), ("Household errors: excess kurtosis", "eps_kurt", "{:.2f}"),
              ("Error spread, top/bottom decile", "hetero_ratio", "{:.2f}")]


def model_table(runs: List[dict]) -> pd.DataFrame:
    rows = []
    for label, key, f in MODEL_ROWS:
        cells = []
        for r in runs:
            v = (r["model"] or {}).get(key)
            try:
                cells.append(f.format(v) if v is not None and np.isfinite(v) else "–")
            except (TypeError, ValueError):
                cells.append(str(v))
        rows.append([label] + cells)
    return pd.DataFrame(rows, columns=["Model"] + [LETTERS[i] for i in range(len(runs))])


def common_indicators(runs: List[dict]) -> Dict[str, str]:
    from . import results
    cols = [results.indicator_columns(r["est"]) for r in runs]
    return {c: lab for c, lab in cols[0].items() if all(c in x for x in cols[1:])}


def common_levels(runs: List[dict]) -> List[int]:
    from . import results
    s = set(results.levels(runs[0]["est"]))
    for r in runs[1:]:
        s &= set(results.levels(r["est"]))
    return sorted(s)


def side_by_side(runs: List[dict], col: str, level: int) -> pd.DataFrame:
    """One row per unit: estimate, SE and CV in each run, and the difference from run A."""
    from . import results
    out = None
    for i, r in enumerate(runs):
        e = r["est"][r["est"]["level"] == level]
        s = results.se(e, col)
        t = pd.DataFrame({"Unit": e["Unit"].astype("int64").to_numpy(), f"{LETTERS[i]}": e[col].to_numpy(),
                          f"{LETTERS[i]}_se": s.to_numpy() if s is not None else np.nan})
        t[f"{LETTERS[i]}_cv_%"] = np.where(t[LETTERS[i]] != 0, 100 * t[f"{LETTERS[i]}_se"] / t[LETTERS[i]].abs(),
                                           np.nan)
        if i == 0 and "nIndividuals" in e:
            t.insert(1, "population", e["nIndividuals"].to_numpy())
        out = t if out is None else out.merge(t, on="Unit", how="outer")
    for i in range(1, len(runs)):
        out[f"{LETTERS[i]}−A"] = out[LETTERS[i]] - out["A"]
    out["Unit"] = out["Unit"].astype("int64")
    return out.sort_values("Unit").reset_index(drop=True)


def summary(df: pd.DataFrame, n: int) -> pd.DataFrame:
    """Each run against run A: agreement of the estimates, and precision."""
    w = df["population"].fillna(0).to_numpy() if "population" in df else np.ones(len(df))
    rows = []
    for i in range(n):
        L = LETTERS[i]
        v = df[L].to_numpy(float)
        ok = np.isfinite(v)
        row = {"Run": L, "Units": int(ok.sum()),
               "Population-weighted mean": float(np.average(v[ok], weights=w[ok])) if w[ok].sum() > 0 else np.nan,
               "Median CV %": float(np.nanmedian(df[f"{L}_cv_%"])) if df[f"{L}_cv_%"].notna().any() else np.nan}
        if i > 0:
            a = df["A"].to_numpy(float)
            m = ok & np.isfinite(a)
            d = v[m] - a[m]
            se = np.sqrt(df[f"{L}_se"].to_numpy(float)[m] ** 2 + df["A_se"].to_numpy(float)[m] ** 2)
            row.update({"Correlation with A": float(np.corrcoef(a[m], v[m])[0, 1]) if m.sum() > 2 else np.nan,
                        "Mean difference from A": float(np.average(d, weights=w[m])) if w[m].sum() > 0 else np.nan,
                        "Mean absolute difference": float(np.mean(np.abs(d))) if d.size else np.nan,
                        "Largest absolute difference": float(np.max(np.abs(d))) if d.size else np.nan,
                        "Units differing by more than 2 SE": int(np.sum(np.abs(d) > 2 * se)) if np.isfinite(se).any()
                        else np.nan})
        rows.append(row)
    return pd.DataFrame(rows)


def scatter_svg(df: pd.DataFrame, i: int, share: bool, label: str) -> str:
    """Run A (x) against run i (y), one point per unit; 45-degree line."""
    from .results import fmt
    L2 = LETTERS[i]
    d = df[np.isfinite(df["A"]) & np.isfinite(df[L2])]
    if d.empty:
        return "<p>No common units.</p>"
    W, H, L, R, T, B = 420, 360, 60, 14, 26, 46
    lo = float(min(d["A"].min(), d[L2].min()))
    hi = float(max(d["A"].max(), d[L2].max()))
    hi = hi if hi > lo else lo + 1
    pad = 0.04 * (hi - lo)
    lo, hi = lo - pad, hi + pad
    if share:
        lo, hi = max(lo, 0.0), min(hi, 1.0)
    X = lambda v: L + (W - L - R) * (v - lo) / (hi - lo)  # noqa: E731
    Y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))  # noqa: E731
    p = [f'<text x="{L}" y="16" font-size="12" font-weight="600" fill="#1c2530">{html.escape(L2)} against A</text>',
         f'<line x1="{X(lo):.1f}" y1="{Y(lo):.1f}" x2="{X(hi):.1f}" y2="{Y(hi):.1f}" stroke="#9aa5b5" '
         f'stroke-dasharray="4 3"/>']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        p.append(f'<text x="{L-6}" y="{Y(v)+4:.1f}" font-size="10" text-anchor="end" fill="#5f6b7a">'
                 f'{html.escape(fmt(v, share))}</text><text x="{X(v):.1f}" y="{H-B+15}" font-size="10" '
                 f'text-anchor="middle" fill="#5f6b7a">{html.escape(fmt(v, share))}</text>')
    for _, r in d.iterrows():
        p.append(f'<circle cx="{X(r["A"]):.1f}" cy="{Y(r[L2]):.1f}" r="3.2" fill="#123a7a" fill-opacity=".65">'
                 f'<title>Unit {int(r["Unit"])}: A {fmt(r["A"], share)}, {L2} {fmt(r[L2], share)}</title></circle>')
    p.append(f'<text x="{(L + W - R) / 2:.0f}" y="{H-10}" font-size="11" text-anchor="middle" fill="#333">Run A</text>'
             f'<text x="14" y="{(T + H - B) / 2:.0f}" font-size="11" text-anchor="middle" fill="#333" '
             f'transform="rotate(-90 14 {(T + H - B) / 2:.0f})">Run {L2}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" style="max-width:{W}px" '
            f'role="img" aria-label="{html.escape(label)}">' + "".join(p) + "</svg>")


def workbook(runs: List[dict], col: str, level: int, dest) -> Path:
    """The comparison as an Excel file: runs, settings, model, summary and side-by-side estimates."""
    dest = Path(dest)
    df = side_by_side(runs, col, level)
    with pd.ExcelWriter(dest) as xw:
        pd.DataFrame([{"Run": LETTERS[i], "Folder": r["dir"], "Title": r["cfg"].title}
                      for i, r in enumerate(runs)]).to_excel(xw, sheet_name="Runs", index=False)
        settings_diff(runs).to_excel(xw, sheet_name="Settings that differ", index=False)
        model_table(runs).to_excel(xw, sheet_name="Model", index=False)
        summary(df, len(runs)).to_excel(xw, sheet_name="Summary", index=False)
        df.to_excel(xw, sheet_name=f"Estimates L{level}"[:31], index=False)
    return dest
