"""Data preparation shared by the run, the checks, the comparison, the model check and the scripts.

Before estimation the app adds, depending on the settings:
* the census weight `_wbsae_pw` = household size x expansion factor (household rows of a census
  sample), or the expansion factor alone / 1 (person rows);
* area means of census variables, `<var>_m<level>`, to both the survey and the census (averaged
  over census rows, weighted by the expansion factor when there is one);
* the survey person weight `_wbsae_wbm` = sampling weight x household size, for benchmarking;
* `_wbsae_lny` = ln(welfare) in the survey, for the "log" transformation of welfare in levels.

`codegen` writes the same steps in Python, R and Stata.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from .methods import LNY, METHODS, PW, WBM, alpha_vars, census_pw, model_var, use_benchmark


def mean_name(var: str, level: int) -> str:
    return f"{var}_m{int(level)}"


def mean_levels(cfg) -> List[int]:
    """Levels of the area means: the main one, then any extra ones (e.g. district and province)."""
    return [int(cfg.area_means_level)] + [int(k) for k in (getattr(cfg, "area_means_levels", None) or [])
                                         if int(k) != int(cfg.area_means_level)]


def derived_names(cfg) -> List[str]:
    return [mean_name(v, lv) for lv in mean_levels(cfg) for v in cfg.area_means]


def unit(area: pd.Series, level: int) -> pd.Series:
    """Area code at `level` (the last `level` digits dropped)."""
    return np.floor(area.astype(float) / 10 ** int(level))


def area_means(cfg, cen: pd.DataFrame, level: int = None) -> Dict[str, pd.Series]:
    """{new name: mean by unit} for the census variables in cfg.area_means, at one level."""
    lv = cfg.area_means_level if level is None else int(level)
    u = unit(cen[cfg.area], lv)
    out = {}
    for v in cfg.area_means:
        if v not in cen.columns:
            raise KeyError(f"area mean variable '{v}' is not in the census file")
        if cfg.census_weight:
            f = cen[cfg.census_weight].astype(float)
            ok = cen[v].notna() & f.notna()
            m = (cen[v] * f).where(ok).groupby(u).sum() / f.where(ok).groupby(u).sum()
        else:
            m = cen[v].groupby(u).mean()
        out[mean_name(v, lv)] = m
    return out


def prepare(cfg, svy: pd.DataFrame, cen: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Survey and census with the variables the app builds (copies; the inputs are not changed)."""
    from .areas import with_area
    svy = with_area(cfg, svy, "survey").copy()
    cen = with_area(cfg, cen, "census").copy()
    if census_pw(cfg) == PW:
        base = cen[cfg.hhsize].astype(float) if cfg.census_rows == "household" else 1.0
        fac = cen[cfg.census_weight].astype(float) if cfg.census_weight else 1.0
        cen[PW] = base * fac if not (np.isscalar(base) and np.isscalar(fac)) else float(base * fac)
    for lv in (mean_levels(cfg) if cfg.area_means else []):
        us = unit(svy[cfg.area], lv)
        uc = unit(cen[cfg.area], lv)
        for name, m in area_means(cfg, cen, lv).items():
            cen[name] = uc.map(m).astype(float)
            svy[name] = us.map(m).astype(float)
    if model_var(cfg) == LNY and cfg.welfare in svy:
        w = svy[cfg.welfare].astype(float)
        svy[LNY] = np.log(w.where(w > 0))
    if use_benchmark(cfg):
        hh = svy[cfg.survey_hhsize].astype(float) if (cfg.survey_hhsize and cfg.census_rows == "household") else 1.0
        svy[WBM] = svy[cfg.survey_weight].astype(float) * hh
    return svy, cen


def survey_vars(cfg) -> List[str]:
    v = [model_var(cfg)] + list(cfg.covariates) + alpha_vars(cfg)
    if cfg.survey_weight:
        v.append(cfg.survey_weight)
    return list(dict.fromkeys(x for x in v if x))


def require_model_sample(cfg, svy: pd.DataFrame):
    """Report when the package's area-size and complete-case rules leave no model sample."""
    variables = [model_var(cfg), cfg.area] + list(cfg.covariates)
    if METHODS[cfg.method].zvar:
        variables += alpha_vars(cfg)
    if cfg.survey_weight:
        variables.append(cfg.survey_weight)
    variables = list(dict.fromkeys(v for v in variables if v))
    missing_columns = [v for v in variables if v not in svy.columns]
    if missing_columns:
        raise ValueError("Survey model variables not found: " + ", ".join(missing_columns))
    counts = svy.groupby(cfg.area, dropna=False)[cfg.area].transform("size")
    eligible = svy.loc[counts >= 3]
    if eligible.empty:
        raise ValueError("No survey rows remain: each survey area has fewer than 3 records. "
                         "Check that the area code identifies areas, not individual households.")
    if not eligible[variables].notna().all(axis=1).any():
        missing = eligible[variables].isna().sum()
        names = ", ".join(f"{name} ({int(n):,} missing)" for name, n in missing.items() if n)
        raise ValueError("No complete survey rows remain in areas with at least 3 records. "
                         f"Check missing model variables: {names}.")


def census_vars(cfg) -> List[str]:
    v = list(cfg.covariates) + alpha_vars(cfg) + [census_pw(cfg)]
    if cfg.plinevar:
        v.append(cfg.plinevar)
    return list(dict.fromkeys(x for x in v if x))


def completeness(cfg, svy: pd.DataFrame, cen: pd.DataFrame) -> dict:
    """Rows kept when every model variable must be present (listwise deletion), overall and by area."""
    out = {}
    for key, df, cols in (("survey", svy, survey_vars(cfg)), ("census", cen, census_vars(cfg))):
        cols = [c for c in cols if c in df.columns]
        ok = df[cols].notna().all(axis=1) if cols else pd.Series(True, index=df.index)
        a = df[cfg.area]
        by = pd.DataFrame({"n": a.groupby(a).size(), "kept": ok.groupby(a).sum()})
        out[key] = {"n": int(len(df)), "kept": int(ok.sum()), "by_area": by,
                    "worst": {c: int(df[c].isna().sum()) for c in cols if df[c].isna().any()}}
    s = out["survey"]["by_area"]
    out["survey_areas_lost"] = sorted(s.index[(s["kept"] == 0) & (s["n"] > 0)].astype("int64").tolist())
    c = out["census"]["by_area"]
    share = 1 - c["kept"] / c["n"]
    out["census_areas_10pct"] = sorted(c.index[share > 0.10].astype("int64").tolist())
    return out
