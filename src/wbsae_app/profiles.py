"""Poverty profiles from the saved simulated welfare (draws.wbsae, written by wbsae with ydump/addvars).

For each profile variable (a census categorical variable), each aggregation level (plus the
national total) and each poverty line:
* population share of each category,
* poverty rate (headcount) in each category,
* share of the poor in each category (the composition of the poor, as in wbsae.proc_stats).

Values are averaged over the Monte Carlo draws; `rate_sd` is their standard deviation across draws.
This is not the bootstrap MSE: it reflects the simulation of household welfare, not the
uncertainty of the model parameters, and understates the total uncertainty.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import numpy as np
import pandas as pd

DRAWS = "draws.wbsae"
NATIONAL = 99   # level code used for the national total


def draw_columns(f) -> List[str]:
    return sorted((c for c in f.columns if c.startswith("_YHAT")), key=lambda c: int(c[5:]))


def group_rates(path, variables: List[str], levels: List[int], plines: List[float],
                plinevar: Optional[str] = None) -> pd.DataFrame:
    from wbsae._io import SaeFile
    f = SaeFile(str(path))
    area = f.col("_ID").astype(float)
    w = f.col("_WEIGHT").astype(float)
    sims = draw_columns(f)
    lines = [("var", f.col(plinevar))] if plinevar else [(z, np.full(area.size, float(z))) for z in plines]
    digits = len(str(int(np.nanmax(area))))
    out = []
    for v in variables:
        cat = f.col(v).astype(float)
        ok = np.isfinite(cat) & np.isfinite(w)
        cats = np.unique(cat[ok])
        for lv in list(levels) + [NATIONAL]:
            unit = np.zeros(area.size) if lv == NATIONAL else np.floor(area / 10 ** lv)
            units, ui = np.unique(unit[ok], return_inverse=True)
            ci = np.searchsorted(cats, cat[ok])
            K = len(cats)
            cell = ui * K + ci
            n_cells = len(units) * K
            wpop = np.bincount(cell, weights=w[ok], minlength=n_cells)
            wunit = np.bincount(ui, weights=w[ok], minlength=len(units))
            for zlab, z in lines:
                rates, shares = [], []
                for s in sims:
                    poor = (f.col(s)[ok] < z[ok]).astype(float)
                    wp = np.bincount(cell, weights=w[ok] * poor, minlength=n_cells)
                    wpu = np.bincount(ui, weights=w[ok] * poor, minlength=len(units))
                    with np.errstate(invalid="ignore", divide="ignore"):
                        rates.append(wp / wpop)
                        shares.append(wp / np.repeat(wpu, K))
                R, S = np.vstack(rates), np.vstack(shares)
                for j in range(n_cells):
                    if wpop[j] == 0:
                        continue
                    u, k = divmod(j, K)
                    out.append({"variable": v, "level": "national" if lv == NATIONAL else int(lv),
                                "Unit": int(units[u]), "poverty_line": zlab, "category": float(cats[k]),
                                "population": float(wpop[j]), "pop_share": float(wpop[j] / wunit[u]),
                                "rate": float(np.nanmean(R[:, j])), "rate_sd": float(np.nanstd(R[:, j])),
                                "poor_share": float(np.nanmean(S[:, j]))})
    return pd.DataFrame(out)


def write(run_dir, cfg, log=print) -> Optional[Path]:
    """Profiles from the draws of a finished run: profiles.csv (and the package's proc_stats output)."""
    import wbsae
    run_dir = Path(run_dir)
    p = run_dir / DRAWS
    if not (p.exists() and cfg.profile_vars):
        return None
    lines = [] if cfg.plinevar else list(cfg.plines)
    if not (lines or cfg.plinevar):
        log("poverty profiles need a poverty line: skipped")
        return None
    df = group_rates(p, cfg.profile_vars, cfg.aggids, lines, cfg.plinevar)
    out = run_dir / "profiles.csv"
    df.to_csv(out, index=False)
    try:   # the package's own profile of the poor (sae proc stats), for reference and the scripts
        ps = wbsae.proc_stats(str(p), list(cfg.aggids), plines=lines or None, plinevar=cfg.plinevar,
                              catvar=list(cfg.profile_vars))
        ps.to_csv(run_dir / "profiles_proc_stats.csv", index=False)
    except Exception as e:  # noqa: BLE001
        log(f"proc_stats not written: {e}")
    return out


def size_mb(n_census: int, reps: int, n_vars: int) -> float:
    return n_census * (reps + 3 + n_vars) * 8 / 1e6
