"""Separate models by group (as the Lao provincial models) and their recombination.

A group is a set of units at one level of the area code (cfg.group_level), usually the
survey-representative units (provinces) or several of them pooled. Each model has its own settings
(covariates, transformation, alpha model, area means) in cfg.models; everything else is shared.

* sub_config(cfg, i): the settings of model i as an ordinary single-model run on that group's data
  (cfg.subset), so readiness, comparison, model check, diagnostics, the run and the scripts all work
  unchanged on it.
* recombine(): units at or below the group level come from their own model. A unit above it (region,
  nation) combines the groups inside it, weighted by population: estimate = sum(N_g est_g) / N and
  MSE = sum((N_g / N)^2 MSE_g), because separate models with separate bootstraps are independent.
  Mean welfare and the FGT measures combine exactly; Gini and GE do not, and are left empty there.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

# settings that each model has on its own; the rest (data, method, indicators, replications ...) are shared
MODEL_KEYS = ("covariates", "transform", "zvar", "yhat", "yhat2", "area_means", "area_means_level",
              "area_means_levels", "selection_method", "selection_pr", "selection_vif", "selection_metric",
              "selection_history")
MIN_HH = 300          # rule of thumb for the survey households of one model (Ahmed et al. 2014)


def normalize_models(models) -> List[dict]:
    out = []
    for i, m in enumerate(models or []):
        m = dict(m)
        name = str(m.get("name") or f"model {i + 1}").strip()
        units = sorted({int(float(u)) for u in (m.get("units") or []) if str(u).strip() != ""})
        if not units:
            continue
        d = {"name": name, "units": units}
        for k in MODEL_KEYS:
            if k in m and m[k] is not None:
                v = m[k]
                if k in ("covariates", "zvar", "yhat", "yhat2", "area_means"):
                    v = [str(x) for x in v if x]
                elif k == "area_means_levels":
                    v = [int(x) for x in v]
                elif k == "area_means_level":
                    v = int(v)
                d[k] = v
        out.append(d)
    return out


def is_grouped(cfg) -> bool:
    return cfg.group_level is not None and bool(cfg.models)


def slug(name: str, i: int) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", str(name)).strip("_")[:30]
    return f"m{i + 1:02d}" + (f"_{s}" if s else "")


def sub_config(cfg, i: int):
    """Model i as an ordinary single-model run on its group's data."""
    from .config import RunConfig
    m = cfg.models[i]
    d = cfg.to_dict()
    for k in MODEL_KEYS:
        if k in m:
            d[k] = m[k]
    d.update(models=[], subset={"level": int(cfg.group_level), "units": list(m["units"])},
             seed=int(cfg.seed) + i + 1, title=f"{cfg.title or 'run'}: {m['name']}")
    d.pop("app_version", None)
    d.pop("schema", None)
    return RunConfig.from_dict(d)


def sub_configs(cfg) -> List[Tuple[str, object]]:
    return [(cfg.models[i]["name"], sub_config(cfg, i)) for i in range(len(cfg.models))]


def model_settings(cfg) -> dict:
    """The settings a new model starts from (the national ones)."""
    return {k: getattr(cfg, k) for k in MODEL_KEYS}


def default_models(cfg, units: List[int], labels: Optional[Dict[int, str]] = None) -> List[dict]:
    """One model per unit of the group level, each starting from the current (national) settings."""
    base = model_settings(cfg)
    return [{"name": (labels or {}).get(int(u)) or str(int(u)), "units": [int(u)], **base} for u in units]


def unit_model(cfg) -> Dict[int, str]:
    """{group-level unit: model name}."""
    return {int(u): m["name"] for m in cfg.models for u in m["units"]}


def groups_table(cfg, svy: pd.DataFrame, cen: pd.DataFrame) -> pd.DataFrame:
    """One row per model: units, survey households and areas, census population, and a size warning."""
    from .methods import census_pw
    lv = int(cfg.group_level)
    us = np.floor(pd.to_numeric(svy[cfg.area], errors="coerce") / 10 ** lv)
    uc = np.floor(pd.to_numeric(cen[cfg.area], errors="coerce") / 10 ** lv)
    pw = census_pw(cfg)
    pop = cen[pw].astype(float) if pw and pw in cen else pd.Series(1.0, index=cen.index)
    rows = []
    for m in cfg.models:
        ks, kc = us.isin(m["units"]), uc.isin(m["units"])
        n = int(ks.sum())
        rows.append({"model": m["name"], "units": ", ".join(str(u) for u in m["units"]),
                     "survey_households": n, "survey_areas": int(svy.loc[ks, cfg.area].nunique()),
                     "census_areas": int(cen.loc[kc, cfg.area].nunique()), "census_population": float(pop[kc].sum()),
                     "covariates": len(m.get("covariates", cfg.covariates)),
                     "note": (f"fewer than {MIN_HH} survey households" if n < MIN_HH else "")})
    t = pd.DataFrame(rows)
    covered = {u for m in cfg.models for u in m["units"]}
    left = sorted(set(uc.dropna().astype("int64")) - covered)
    t.attrs["not_covered"] = left
    return t


def coverage_problems(cfg, cen_units: List[int]) -> Tuple[List[str], List[str]]:
    """(errors, warnings) about how the models cover the census units of the group level."""
    errs, warns = [], []
    seen: Dict[int, str] = {}
    for m in cfg.models:
        for u in m["units"]:
            if u in seen:
                errs.append(f"unit {u} is in two models ({seen[u]} and {m['name']})")
            seen[u] = m["name"]
    left = sorted(set(cen_units) - set(seen))
    if left:
        warns.append(f"{len(left)} census unit(s) at the group level are in no model and get no estimates: "
                     + ", ".join(map(str, left[:12])) + (" ..." if len(left) > 12 else ""))
    extra = sorted(set(seen) - set(cen_units))
    if extra:
        errs.append("model unit(s) not in the census at the group level: " + ", ".join(map(str, extra[:12])))
    names = [m["name"] for m in cfg.models]
    if len(set(names)) < len(names):
        errs.append("two models have the same name")
    return errs, warns


# ---------------------------------------------------------------- recombination
def label_units(est, areas, aggids):
    """Give real codes to the units sae numbers 0. sae labels any aggregation level with a single unit 0
    (e.g. the county and the nation in a one-county model); those rows are identical (the whole model), so
    they take, in order, the codes of the levels that have one unit: trunc(area / 10^a).
    (Self-contained: the generated Python script embeds this function.)"""
    import numpy as np
    areas = np.asarray(areas, dtype=float)
    areas = areas[np.isfinite(areas)]
    singles = []
    for a in sorted(aggids):
        u = np.unique(np.trunc(areas / 10 ** a))
        if len(u) == 1:
            singles.append(float(u[0]))
    est = est.copy()
    zero = np.flatnonzero(est["Unit"].to_numpy(dtype=float) == 0)
    for i, code in zip(zero, singles):
        est.iloc[i, est.columns.get_loc("Unit")] = code
    return est


def recombine_tables(ests, group_level):
    """One estimates table from separate models' tables [(name, table)] (as written by a run).

    Units at or below the group level (digits dropped <= group_level) come from their own model. A unit
    above it combines the groups inside it, weighted by population (nIndividuals): estimate =
    sum(N_g est_g) / N, MSE = sum((N_g / N)^2 MSE_g), SE = sqrt(sum((N_g / N)^2 SE_g^2)). Mean welfare and
    FGT measures only; other indicators (Gini, GE) are left empty above the group level.
    (Self-contained: the generated Python script embeds this function.)
    """
    import re
    import numpy as np
    import pandas as pd

    def combinable(c):
        base = "Mean" if c == "StdErr" else re.sub(r"^(mse_|se_)", "", c)
        return bool(re.fullmatch(r"(?:avg_|bm_)?(?:fgt[012](?:_.+)?|Mean)", base))

    parts = []
    for name, e in ests:
        e = e.copy()
        e["Unit"] = e["Unit"].astype("int64")
        d = e["Unit"].astype(str).str.len()
        e["_lv"] = d.max() - d
        e["model"] = name
        parts.append(e)
    allp = pd.concat(parts, ignore_index=True)
    own = allp[allp["_lv"] <= group_level]
    up = allp[allp["_lv"] > group_level]
    skip = {"Unit", "nHHLDs", "nIndividuals", "model", "MC", "BS", "_lv"}
    vals = [c for c in allp.columns if c not in skip and pd.api.types.is_numeric_dtype(allp[c])]
    rows = []
    for (u, lv), g in up.groupby(["Unit", "_lv"], sort=True):
        n = g["nIndividuals"].astype(float)
        w = n / n.sum()
        r = {"Unit": int(u), "_lv": lv, "model": "combined: " + ", ".join(g["model"]), "nIndividuals": n.sum()}
        for c in ("MC", "BS"):
            if c in g:
                r[c] = g[c].iloc[0]
        if "nHHLDs" in g:
            r["nHHLDs"] = g["nHHLDs"].astype(float).sum()
        for c in vals:
            x = g[c].astype(float)
            if not combinable(c):
                r[c] = np.nan
            elif c.startswith("mse_"):
                r[c] = float((w ** 2 * x).sum())
            elif c.startswith("se_") or c == "StdErr":
                r[c] = float(np.sqrt((w ** 2 * x ** 2).sum()))
            else:
                r[c] = float((w * x).sum())
        rows.append(r)
    res = pd.concat([own] + ([pd.DataFrame(rows)] if rows else []), ignore_index=True)
    res = res.sort_values(["_lv", "Unit"], kind="mergesort").reset_index(drop=True)
    cols = [c for c in ests[0][1].columns if c in res] + ["model"]
    return res[cols]


def recombine(cfg, ests: List[Tuple[str, pd.DataFrame]]) -> pd.DataFrame:
    return recombine_tables(ests, int(cfg.group_level))


def not_combined(est: pd.DataFrame) -> List[str]:
    """Indicator columns that cannot be combined above the group level (left empty there)."""
    skip = {"Unit", "nHHLDs", "nIndividuals", "level", "model", "MC", "BS"}
    out = []
    for c in est.columns:
        if c in skip or c.startswith(("mse_", "se_")) or c == "StdErr" or not pd.api.types.is_numeric_dtype(est[c]):
            continue
        if not re.fullmatch(r"(?:avg_|bm_)?(?:fgt[012](?:_.+)?|Mean)", c):
            out.append(c)
    return out
