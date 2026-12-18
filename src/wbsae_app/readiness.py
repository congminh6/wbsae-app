"""Data readiness: checks run before a model run.

ERROR items block the run; WARNING items are shown and the user decides. Each item names the
wizard step where it can be fixed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

import numpy as np
import pandas as pd

from .config import RunConfig
from .data import read_table
from .methods import FGT, METHODS, TRANSFORMS, alpha_vars
from .prep import completeness, derived_names, prepare

ERROR, WARNING, INFO = "ERROR", "WARNING", "INFO"


@dataclass
class Issue:
    level: str
    step: str
    message: str


def has_errors(issues: List[Issue]) -> bool:
    return any(i.level == ERROR for i in issues)


def check(cfg: RunConfig) -> List[Issue]:
    """All checks. With separate models by group, each model is checked on its own data; a message that
    every model shares is shown once, the others name their model."""
    from . import groups
    if not groups.is_grouped(cfg):
        return _check_one(cfg)
    out: List[Issue] = []
    try:
        cen = read_table(cfg.census_path)
        from .areas import with_area
        c0 = RunConfig.from_dict({**cfg.to_dict(), "models": [], "subset": None})
        cen = with_area(c0, cen, "census")
        units = sorted(set(np.floor(pd.to_numeric(cen[cfg.area], errors="coerce").dropna()
                                    / 10 ** cfg.group_level).astype("int64")))
        errs, warns = groups.coverage_problems(cfg, units)
        out += [Issue(ERROR, "Model", f"Model groups: {e}.") for e in errs]
        out += [Issue(WARNING, "Model", f"Model groups: {w}.") for w in warns]
    except Exception as e:  # noqa: BLE001
        out.append(Issue(ERROR, "Model", f"Model groups cannot be checked: {e}"))
    per = [(name, _check_one(sc)) for name, sc in groups.sub_configs(cfg)]
    seen = set()
    for name, issues in per:
        for i in issues:
            if all(any(j.level == i.level and j.message == i.message for j in other) for _, other in per):
                if (i.level, i.message) not in seen:
                    seen.add((i.level, i.message))
                    out.append(i)
            else:
                out.append(Issue(i.level, i.step, f"Model {name}: {i.message}"))
    return out


def _check_one(cfg: RunConfig) -> List[Issue]:
    out: List[Issue] = []
    add = lambda lvl, step, msg: out.append(Issue(lvl, step, msg))  # noqa: E731

    # ---- 1. data ----
    svy = cen = None
    for label, path in (("Survey", cfg.survey_path), ("Census", cfg.census_path)):
        if not path:
            add(ERROR, "Input data", f"{label} file not selected.")
            continue
        try:
            df = read_table(path)
        except Exception as e:  # noqa: BLE001
            add(ERROR, "Input data", f"{label} file cannot be read: {e}")
            continue
        if label == "Survey":
            svy = df
        else:
            cen = df
    if svy is not None and cen is not None:
        from .areas import build_problems, with_area
        if cfg.area_build:
            for msg in build_problems(cfg, svy, cen):
                add(ERROR, "Input data", f"Building the area code: {msg}.")
        try:
            svy, cen = with_area(cfg, svy, "survey"), with_area(cfg, cen, "census")
        except Exception as e:  # noqa: BLE001  (crosswalk problems)
            add(ERROR, "Input data", f"Area code: {e}")
            return out
        if cfg.subset and (svy.empty or cen.empty):
            add(ERROR, "Model", "This model has no " + ("survey" if svy.empty else "census") + " rows in its units.")
            return out
    if svy is None or cen is None:
        return out
    if len(cen) < len(svy):
        add(WARNING, "Input data", f"The census has fewer rows ({len(cen):,}) than the survey ({len(svy):,}). "
                                   "Check that the two files are not swapped.")

    # census weight and area means need these columns before the data can be prepared
    for name, col in (("Census expansion factor", cfg.census_weight), ("Household size (survey)", cfg.survey_hhsize)):
        df, where = (cen, "census") if name.startswith("Census") else (svy, "survey")
        if col and col not in df.columns:
            add(ERROR, "Map variables", f"{name} '{col}' is not in the {where} file.")
            return out
        if col and not pd.api.types.is_numeric_dtype(df[col]):
            add(ERROR, "Map variables", f"{name} '{col}' is not numeric.")
            return out
        if col and ((df[col] <= 0).any() or df[col].isna().any()):
            add(ERROR, "Map variables", f"{name} '{col}' has missing, zero or negative values.")
            return out
    if cfg.census_weight:
        f = cen[cfg.census_weight]
        add(INFO, "Map variables", f"Census expansion factor '{cfg.census_weight}': the census file stands for "
                                   f"{f.sum():,.0f} households (rows weighted by {f.min():g} to {f.max():g}).")
    bad_means = [v for v in cfg.area_means if v not in cen.columns or not pd.api.types.is_numeric_dtype(cen[v])]
    if bad_means:
        add(ERROR, "Map variables", f"Area means: {', '.join(bad_means)} not numeric census variables.")
        return out
    if cfg.area and cfg.area in svy.columns and cfg.area in cen.columns:
        try:
            svy, cen = prepare(cfg, svy, cen)
        except KeyError:
            pass        # a variable is missing: reported by the checks below
        except Exception as e:  # noqa: BLE001
            add(ERROR, "Map variables", f"The data cannot be prepared: {e}")
            return out

    # ---- 2. variables ----
    def need(df, name, col, where, numeric=True):
        if not col:
            add(ERROR, "Map variables", f"{name} not selected.")
            return False
        if col not in df.columns:
            add(ERROR, "Map variables", f"{name} '{col}' is not in the {where} file.")
            return False
        if numeric and not pd.api.types.is_numeric_dtype(df[col]):
            add(ERROR, "Map variables", f"{name} '{col}' in the {where} file is not numeric.")
            return False
        return True

    ok_y = need(svy, "Welfare variable", cfg.welfare, "survey")
    ok_a = need(svy, "Area variable", cfg.area, "survey") & need(cen, "Area variable", cfg.area, "census")
    ok_id = need(cen, "Household id", cfg.uniqid, "census")
    if cfg.survey_weight:
        if need(svy, "Survey weight", cfg.survey_weight, "survey"):
            w = svy[cfg.survey_weight]
            if (w <= 0).any() or w.isna().any():
                add(ERROR, "Map variables", f"Survey weight '{cfg.survey_weight}' has missing, zero or negative values.")
    else:
        add(WARNING, "Map variables", "No survey weight selected: the model is fitted unweighted.")
    if cfg.survey_cluster and need(svy, "Survey clusters (PSU)", cfg.survey_cluster, "survey"):
        c = svy[cfg.survey_cluster]
        if c.isna().any():
            add(ERROR, "Map variables", f"Survey clusters '{cfg.survey_cluster}' has missing values.")
        elif ok_a and svy.groupby(cfg.survey_cluster)[cfg.area].nunique().max() > 1:
            add(WARNING, "Map variables", f"Some survey clusters ('{cfg.survey_cluster}') span more than one area: "
                "standard errors of direct estimates by area treat each part as a separate cluster.")
        else:
            n = svy.groupby(cfg.area)[cfg.survey_cluster].nunique() if ok_a else None
            msg = f"Survey clusters: {c.nunique():,} PSUs"
            if n is not None:
                msg += (f", {n.median():.0f} per area (median); {int((n < 2).sum())} areas have fewer than 2, "
                        "so their direct intervals cannot be computed.")
            add(INFO, "Map variables", msg)

    if cfg.census_rows == "household":
        if need(cen, "Household size", cfg.hhsize, "census"):
            h = cen[cfg.hhsize]
            if h.isna().any() or (h <= 0).any():
                add(ERROR, "Map variables", f"Household size '{cfg.hhsize}' has missing, zero or negative values.")
            elif (h == 1).all():
                add(WARNING, "Map variables", f"Household size '{cfg.hhsize}' is 1 for every row. If each census row is a "
                                              "person, choose 'a person' as the census row type.")
    else:
        add(INFO, "Map variables", "Census rows are persons: every row gets weight 1 (no household size).")
        if cfg.hhsize and cfg.hhsize in cen.columns and (cen[cfg.hhsize] > 1).any():
            add(WARNING, "Map variables", f"Census rows are set to persons, but '{cfg.hhsize}' has values above 1. If rows are "
                                          "households, choose 'a household'; otherwise population totals are wrong.")

    if ok_id and cen[cfg.uniqid].duplicated().any():
        add(ERROR, "Map variables", f"Census id '{cfg.uniqid}' is not unique ({int(cen[cfg.uniqid].duplicated().sum()):,} duplicates).")

    if ok_y:
        y = svy[cfg.welfare]
        if y.isna().any():
            add(WARNING, "Map variables", f"Welfare has {int(y.isna().sum()):,} missing values; those households are dropped.")
        if cfg.transform == "bcox" and (y.dropna() <= 0).any():
            add(ERROR, "Model", f"Box-Cox needs positive values; "
                                          f"{int((y <= 0).sum()):,} survey values of '{cfg.welfare}' are zero or negative.")
        if cfg.transform == "log" and cfg.welfare_log:
            add(ERROR, "Model", f"'{cfg.welfare}' is marked as already in logs (step 2), so the 'log' transformation "
                                "would take the log twice. Choose none, Box-Cox or log-shift, or untick 'in logs'.")
        elif cfg.transform == "log" and (y.dropna() <= 0).any():
            add(WARNING, "Model", f"The log transformation drops {int((y <= 0).sum()):,} survey households with zero "
                                  f"or negative '{cfg.welfare}'.")
        if cfg.welfare_log and y.dropna().max() > 30:
            add(ERROR, "Model", f"'{cfg.welfare}' is marked as already in logs (step 2), but it goes up to "
                                f"{y.max():,.0f} (exp of that overflows). Untick 'in logs', or select the log of welfare.")
        elif not cfg.welfare_log and (y.dropna() > 0).all() and y.dropna().max() < 30 and y.std() < 3 \
                and (y.dropna() < 1).mean() < 0.01 and y.skew() < 0.5:
            add(WARNING, "Model", f"'{cfg.welfare}' looks like log welfare. If it is, tick 'in logs' in step 2 so the "
                                            "estimates are converted back to welfare levels.")

    if ok_a:
        sa, ca = svy[cfg.area], cen[cfg.area]
        for lbl, a in (("survey", sa), ("census", ca)):
            if a.isna().any():
                add(ERROR, "Map variables", f"Area variable has missing values in the {lbl} file.")
            elif not np.allclose(an := pd.to_numeric(a, errors="coerce").astype(float).to_numpy(), np.round(an)) \
                    or (an <= 0).any():
                add(ERROR, "Map variables", f"Area codes in the {lbl} file must be positive whole numbers.")
        missing = set(sa.dropna().unique()) - set(ca.dropna().unique())
        if missing:
            add(ERROR, "Map variables", f"{len(missing)} survey area(s) are not in the census, e.g. {sorted(missing)[:5]}.")
        n_c, n_s = ca.nunique(), sa.nunique()
        add(INFO, "Map variables", f"{n_s:,} of {n_c:,} census areas are sampled ({n_c - n_s:,} out of sample).")
        small = (sa.value_counts() < 3).sum()
        if small:
            add(WARNING, "Map variables", f"{small} sampled area(s) have fewer than 3 survey households.")
        lens = ca.dropna().astype("int64").astype(str).str.len()
        if lens.nunique() > 1:
            add(ERROR, "Map variables", f"Area codes have {lens.min()} to {lens.max()} digits. Use codes with the same "
                                        "number of digits everywhere (e.g. 01005 written as 101005), so that "
                                        "aggregation levels mean the same thing for every area.")
        digits = len(str(int(ca.max()))) if ca.notna().any() else 0
        bad = [a for a in cfg.aggids if a >= digits]
        if bad:
            add(ERROR, "Indicators & simulation", f"Aggregation level(s) {bad} remove every digit of the {digits}-digit area code.")

    if not cfg.covariates:
        add(ERROR, "Map variables", "No covariates selected.")
    usable = []
    for c in list(dict.fromkeys(list(cfg.covariates) + alpha_vars(cfg))):
        if not (need(svy, "Covariate", c, "survey") & need(cen, "Covariate", c, "census")):
            continue
        if svy[c].nunique() < 2:
            add(ERROR, "Map variables", f"Covariate '{c}' is constant in the survey.")
            continue
        usable.append(c)
    derived = set(derived_names(cfg))
    from .compare import compare
    cmp = compare(cfg, svy, cen, [c for c in usable if c not in derived]) if usable else None
    if cmp is not None and len(cmp):
        for _, r in cmp.iterrows():
            if not r["flags"]:
                continue
            what = {"mean": f"means differ (survey {r['mean_survey']:.3g}, census {r['mean_census']:.3g})",
                    "distribution": f"distributions differ (KS distance {r['ks']:.2f})",
                    "shares": f"category shares differ by up to {100 * r['share_diff']:.0f} points",
                    "outside survey range": f"{100 * r['outside']:.1f}% of census rows are outside the survey's "
                                            "range (outlier predictions)"}
            add(WARNING, "Map variables", f"Covariate '{r['variable']}': " + "; ".join(what[f] for f in r["flags"])
                + ". Check that it is defined the same way in both files (see 'Compare survey and census').")
    n_area_cov = len([c for c in cfg.covariates if c in derived])
    if ok_a and n_area_cov > np.sqrt(max(svy[cfg.area].nunique(), 1)):
        add(WARNING, "Map variables", "More area-mean covariates than √(number of survey areas): they over-fit easily.")

    # records lost to missing values (listwise deletion over all model variables)
    if ok_a and ok_y:
        comp = completeness(cfg, svy, cen)
        for key, label in (("survey", "Survey"), ("census", "Census")):
            c = comp[key]
            lost = c["n"] - c["kept"]
            if lost:
                worst = ", ".join(f"{k} ({v:,})" for k, v in sorted(c["worst"].items(), key=lambda kv: -kv[1])[:4])
                lvl = WARNING if lost / max(c["n"], 1) > 0.02 else INFO
                add(lvl, "Map variables", f"{label}: {lost:,} of {c['n']:,} rows ({100 * lost / c['n']:.1f}%) have a "
                                          f"missing model variable and are left out. Most missing: {worst}.")
            else:
                add(INFO, "Map variables", f"{label}: all {c['n']:,} rows have every model variable.")
        if comp["survey_areas_lost"]:
            add(WARNING, "Map variables", f"{len(comp['survey_areas_lost'])} survey area(s) lose all their households to "
                                          f"missing values and become out of sample, e.g. {comp['survey_areas_lost'][:5]}.")
        if comp["census_areas_10pct"]:
            add(WARNING, "Map variables", f"{len(comp['census_areas_10pct'])} area(s) lose more than 10% of census rows "
                                          f"to missing values; their population is undercounted, e.g. "
                                          f"{comp['census_areas_10pct'][:5]}.")

    # ---- maps (optional) ----
    if cfg.boundary_path:
        from . import geo
        try:
            feats = geo.read_boundaries(cfg.boundary_path)
        except Exception as e:  # noqa: BLE001
            add(WARNING, "Input data", f"Boundary file cannot be read, so there will be no maps: {e}")
            feats = None
        if feats is not None:
            if not cfg.boundary_id:
                add(WARNING, "Map variables", "Boundary file given but no area code column chosen: no maps.")
            elif cfg.boundary_id not in feats[0].props:
                add(WARNING, "Map variables", f"Column '{cfg.boundary_id}' is not in the boundary file: no maps.")
            elif ok_a:
                units = {int(a) // 10 ** cfg.boundary_level for a in cen[cfg.area].dropna().unique()}
                m = geo.match(feats, cfg.boundary_id, cfg.boundary_level, cfg.boundary_level, sorted(units))
                if m["matched"] == 0:
                    add(WARNING, "Map variables", f"No boundary code matches the census area codes (level "
                                                  f"{cfg.boundary_level}). Boundary codes look like {m['no_estimate']}; "
                                                  f"census codes like {m['no_polygon']}.")
                else:
                    lvl = "areas" if cfg.boundary_level == 0 else f"level {cfg.boundary_level}"
                    add(INFO, "Map variables", f"Maps: {m['matched']:,} of {m['estimates']:,} census {lvl} have a "
                                               f"boundary.")
                    if m["n_no_polygon"]:
                        add(WARNING, "Map variables", f"{m['n_no_polygon']:,} census unit(s) have no boundary and will "
                                                      f"be missing from maps, e.g. {m['no_polygon']}.")
                bad = [a for a in cfg.aggids if a < cfg.boundary_level]
                if bad:
                    add(INFO, "Map variables", f"Level(s) {bad} are finer than the boundaries and cannot be mapped.")

    # ---- 3. model ----
    m = METHODS.get(cfg.method)
    if m is None:
        add(ERROR, "Model", f"Unknown method '{cfg.method}'.")
        return out
    if cfg.engine != "python":
        add(ERROR, "Model", "Only the Python engine is available in this version.")
    if cfg.transform not in m.transforms:
        add(ERROR, "Model", f"{TRANSFORMS.get(cfg.transform, cfg.transform)} is not available for {m.label}.")
    if cfg.transform == "lnskew_w" and not cfg.survey_weight:
        add(ERROR, "Model", "The weighted log-shift (lnskew_w) needs a survey weight.")
    if alpha_vars(cfg) and not m.zvar:
        add(WARNING, "Model", f"{m.label} has no alpha model; the alpha-model variables are ignored.")
    if m.zvar and ok_a and ok_y and cfg.covariates:
        from .prep import require_model_sample
        try:
            require_model_sample(cfg, svy)
        except ValueError as e:
            add(ERROR, "Model", str(e))
    if m.twofold and ok_a:
        digits = len(str(int(cen[cfg.area].max())))
        if not 1 <= cfg.reml2_area_digits < digits:
            add(ERROR, "Model", f"Two-fold model: the area is the subarea code without its last "
                                          f"{cfg.reml2_area_digits} digit(s); choose 1 to {digits - 1}.")

    if cfg.subset and cfg.covariates and not has_errors(out):
        # one of several separate models: fit it now, a model on a few areas may not be estimable
        from . import fitmodel
        try:
            r = fitmodel.fit(cfg, svy)
            if not (r["sigma_eta2"] > 0):
                add(ERROR, "Model", f"The variance of the area effects is estimated at zero or below "
                                    f"({r['n_areas']} survey areas): pool these units with a neighbour (step 2, "
                                    "model groups) or use fewer covariates.")
            elif r["n_areas"] < 10:
                add(WARNING, "Model", f"Only {r['n_areas']} survey areas: the area-effect variance is imprecise. "
                                      "Consider pooling with a neighbour (step 2, model groups).")
            if r["n"] < 300:
                add(WARNING, "Model", f"{r['n']} survey households: fewer than 300 (rule of thumb for one model).")
        except Exception as e:  # noqa: BLE001
            why = ("the variance of the area effects is estimated below zero (too few areas or too little "
                   "variation between them)" if "sigma eta" in str(e).lower() else str(e))
            add(ERROR, "Model", f"The model cannot be fitted on these units: {why}. Pool them with a neighbour "
                                "(step 2, model groups) or use fewer covariates.")

    # ---- 4. simulation and indicators ----
    if cfg.benchmark_level is not None:
        if not m.benchmark:
            add(WARNING, "Indicators & simulation", f"Benchmarking is available for the CensusEB methods only; it is "
                                                    f"ignored for {m.label}.")
        elif not cfg.survey_weight:
            add(ERROR, "Indicators & simulation", "Benchmarking needs the survey sampling weight (step 2).")
        else:
            if cfg.benchmark_level < min(cfg.aggids):
                add(ERROR, "Indicators & simulation", f"The benchmark level ({cfg.benchmark_level}) must be at least the "
                                                      f"finest aggregation level ({min(cfg.aggids)}).")
            if not cfg.benchmark_indicators:
                add(ERROR, "Indicators & simulation", "Choose what to benchmark (poverty headcount and/or mean).")
            bad_bm = [b for b in cfg.benchmark_indicators if b not in ("fgt0", "mean")]
            if bad_bm:
                add(ERROR, "Indicators & simulation", f"Benchmarking works for the poverty headcount (fgt0) and mean "
                                                      f"welfare only, not {', '.join(bad_bm)}.")
            if "fgt0" in cfg.benchmark_indicators and "fgt0" not in cfg.indicators:
                add(ERROR, "Indicators & simulation", "Benchmarking the headcount needs the FGT0 indicator.")
            if cfg.census_rows == "household" and not cfg.survey_hhsize:
                add(WARNING, "Indicators & simulation", "Benchmarking: no survey household size, so the direct "
                                                        "estimates weight households, not people (step 2).")
            if ok_a:
                n = (svy[cfg.area] // 10 ** cfg.benchmark_level).value_counts()
                small = int((n < 100).sum())
                if small:
                    add(WARNING, "Indicators & simulation", f"Benchmarking: {small} of {len(n)} benchmark units have "
                                                            "fewer than 100 survey households; their direct estimates "
                                                            "are noisy. Benchmark only where the survey is representative.")
    if not cfg.indicators:
        add(ERROR, "Indicators & simulation", "No indicators selected.")
    if FGT & set(cfg.indicators):
        if cfg.plinevar:
            need(cen, "Poverty line variable", cfg.plinevar, "census")
        elif not cfg.plines:
            add(ERROR, "Indicators & simulation", "Poverty indicators need at least one poverty line (or a poverty line variable).")
        elif any(p <= 0 for p in cfg.plines):
            add(ERROR, "Indicators & simulation", "Poverty lines must be positive.")
        elif ok_y:
            lev = np.exp(svy[cfg.welfare].clip(upper=30)) if cfg.welfare_log else svy[cfg.welfare]
            share = [float((lev < p).mean()) for p in cfg.plines]
            for p, s in zip(cfg.plines, share):
                if s in (0.0, 1.0):
                    add(WARNING, "Indicators & simulation", f"Poverty line {p:g} is {'below' if s == 0 else 'above'} every "
                                                       "survey welfare value. Check units (per capita, per day / year).")
    if cfg.profile_vars or cfg.save_draws:
        if not m.ydump:
            add(WARNING, "Indicators & simulation", f"Saving draws and poverty profiles are not available for {m.label}; "
                                                    "they are skipped.")
        else:
            for v in cfg.profile_vars:
                if v not in cen.columns or not pd.api.types.is_numeric_dtype(cen[v]):
                    add(ERROR, "Indicators & simulation", f"Profile variable '{v}' is not a numeric census variable.")
                    continue
                k = cen[v].nunique()
                if k > 30:
                    add(ERROR, "Indicators & simulation", f"Profile variable '{v}' has {k} values: use a categorical "
                                                          "variable (30 values at most).")
                elif k > 15:
                    add(WARNING, "Indicators & simulation", f"Profile variable '{v}' has {k} categories; tables get long.")
            if cfg.profile_vars and not (cfg.plines or cfg.plinevar):
                add(ERROR, "Indicators & simulation", "Poverty profiles need a poverty line.")
            from .profiles import size_mb
            reps = cfg.mcrep if m.reps == "mcbs" else cfg.rep
            mb = size_mb(len(cen), reps, len(cfg.profile_vars))
            keep = "kept in the run folder" if cfg.save_draws else "deleted after the profiles are written"
            add(WARNING if mb > 1000 else INFO, "Indicators & simulation",
                f"Simulated welfare for every census household: about {mb:,.0f} MB, {keep}.")
    reps = (cfg.mcrep, cfg.bsrep) if m.reps == "mcbs" else (cfg.rep,)
    if min(reps) < 1:
        add(ERROR, "Indicators & simulation", "Replications must be at least 1.")
    elif min(reps) < 50:
        add(WARNING, "Indicators & simulation", "Fewer than 50 replications: fine for a test run, not for final estimates.")
    return out
