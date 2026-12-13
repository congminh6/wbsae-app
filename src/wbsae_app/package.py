"""All results of one run in one place: results_full.xlsx, model.json and figures/ in the run folder.

Workbook sheets
    Read me              run, settings, versions; what each sheet holds
    Survey vs model      direct survey estimates vs the model at the survey-representative level and
                         nationally (mean welfare, poverty), with 95% intervals
    Models               separate models by group: units, survey households, census population
    Fit and checks by model  R2, variance components, normality, xb and twentile summaries per model
    Coefficients by model    each model's coefficients (each model's own workbook is in models/)
    Area codes           survey vs census by level: units matched, survey-only, census-only; welfare
                         variance between units (location effects); per parent unit; mismatched codes
    Area codes summary   units, households and population at every aggregation level
    Area codes by unit   one row per unit and level: census and survey counts, sampled or not
    Covariates (all)     survey-census comparison of every numeric variable in both files
    Covariates (model)   the same for the model's covariates, nationally and by domain
    Model                GLS coefficients, SE, p-value, VIF
    Variance             R2, variance components, area share, sample sizes, alpha model
    Assumptions          normality of area effects and household errors, heteroskedasticity
    Normality            skewness, kurtosis, Shapiro-Wilk, Jarque-Bera of welfare (model scale), residuals
                         and area effects, with a reading
    xb check             linear prediction by 100 quantiles, survey vs census (mean, SD, gap)
    Twentile check       share below each survey percentile line: survey, model in-sample and
                         out-of-sample (area folds), in points and relative
    Stability            coefficients refitted without a tenth of the areas at a time
    Estimates L<k>       estimates at level k with SE, CV and 95% interval for every indicator
    Direct vs model L<k> direct survey estimates next to the model estimates
    Profiles             poverty profiles, when requested

figures/: maps (estimate and CV, every indicator and level the boundaries allow), diagnostic plots,
direct-vs-model charts and survey-census distributions of the model covariates, as SVG files.

prepare() needs the census and runs before the simulation (the worker then frees the census);
build() writes everything after it. ensure() builds the package for an older run on demand.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd

WORKBOOK, MODEL_JSON, FIGURES = "results_full.xlsx", "model.json", "figures"
SVG_NS = 'xmlns="http://www.w3.org/2000/svg"'


class _Skip(Exception):
    pass


def models_sheets(run_dir, cfg, pre: dict) -> List[tuple]:
    """Sheets of a run with separate models: the groups, and each model's coefficients, fit and checks
    (from models/<model>/model.json; each model's own workbook has everything else)."""
    from . import groups
    run_dir = Path(run_dir)
    out = []
    if "groups" in pre:
        out.append(("Models", pre["groups"]))
    coefs, fits = [], []
    for i, m in enumerate(cfg.models):
        p = run_dir / "models" / groups.slug(m["name"], i) / MODEL_JSON
        if not p.exists():
            continue
        js = json.loads(p.read_text(encoding="utf-8"))
        c = pd.DataFrame(js.get("coef", []))
        c.insert(0, "model", m["name"])
        coefs.append(c)
        fits.append({"model": m["name"], "transformation": m.get("transform", cfg.transform),
                     "covariates": ", ".join(m.get("covariates", cfg.covariates)),
                     **{k: js.get(k) for k in ("n", "n_areas", "k", "r2", "r2_adj", "sigma_eta2", "sigma_eps2",
                                                "area_share", "eta_skew", "eta_kurt", "eps_skew", "eps_kurt",
                                                "eps_shapiro_p", "hetero_ratio", "xb_gap_max",
                                                "twentile_mean_abs_pp")}})
    if fits:
        out.append(("Fit and checks by model", pd.DataFrame(fits)))
    if coefs:
        out.append(("Coefficients by model", pd.concat(coefs, ignore_index=True)))
    return out


def _no_log(msg: str) -> None:
    pass


# ---------------------------------------------------------------- parts that need the census
def area_codes(cfg, svy: pd.DataFrame, cen: pd.DataFrame, levels: List[int]):
    """Survey vs census by aggregation level: (summary by level, detail by unit)."""
    one = pd.Series(1.0, index=cen.index)
    cw = cen["_wbsae_pw"].astype(float) if "_wbsae_pw" in cen else one          # people (prep.prepare)
    ef = cen[cfg.census_weight].astype(float) if cfg.census_weight and cfg.census_weight in cen else one
    if cfg.census_rows == "person" and cfg.hhsize and cfg.hhsize in cen:      # a person is 1/size of a household
        hh_c = ef / cen[cfg.hhsize].astype(float).clip(lower=1)
    else:
        hh_c = ef
    ca = cen[cfg.area].astype("int64")
    sa = svy[cfg.area].astype("int64")
    psu = svy[cfg.survey_cluster] if cfg.survey_cluster and cfg.survey_cluster in svy else None
    summ, detail = [], []
    for k in sorted(set(levels)):
        cu, su = ca // 10 ** k, sa // 10 ** k
        c = pd.DataFrame({"unit": cu, "census_rows": 1, "census_households": hh_c, "census_population": cw}
                         ).groupby("unit").sum()
        s = pd.DataFrame({"unit": su, "survey_households": 1}).groupby("unit").sum()
        if psu is not None:
            s["survey_psus"] = pd.DataFrame({"unit": su, "psu": psu}).groupby("unit")["psu"].nunique()
        d = c.join(s, how="outer").fillna(0)
        d["in_survey"] = d["survey_households"] > 0
        d["in_census"] = d["census_rows"] > 0
        d.insert(0, "level", k)
        detail.append(d.reset_index())
        summ.append({"level": k, "units_in_census": int(d["in_census"].sum()),
                     "units_in_survey": int(d["in_survey"].sum()),
                     "units_only_in_census (model only)": int((d["in_census"] & ~d["in_survey"]).sum()),
                     "units_only_in_survey (not estimable)": int((d["in_survey"] & ~d["in_census"]).sum()),
                     "census_population": float(d["census_population"].sum()),
                     "population_in_sampled_units_%": float(100 * d.loc[d["in_survey"], "census_population"].sum()
                                                             / max(d["census_population"].sum(), 1)),
                     "survey_households": int(d["survey_households"].sum()),
                     "survey_households_per_sampled_unit (median)":
                         float(d.loc[d["in_survey"], "survey_households"].median()) if d["in_survey"].any() else 0.0})
    return pd.DataFrame(summ), pd.concat(detail, ignore_index=True)


def comparisons(cfg, svy: pd.DataFrame, cen: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Survey-census comparison: every shared numeric variable, and the model covariates by domain."""
    from . import compare
    from .data import numeric_columns
    from .prep import derived_names
    skip = set(derived_names(cfg)) | {cfg.area, cfg.uniqid, cfg.survey_weight, cfg.welfare, cfg.census_weight,
                                      cfg.survey_cluster, "_wbsae_pw", "_wbsae_wbm"}
    both = [c for c in numeric_columns(svy) if c in cen.columns and c not in skip and not c.startswith("_wbsae")]
    cov = [c for c in cfg.covariates if c in both]
    allv = cov + [c for c in both if c not in cov]
    out = {"all": _flat(compare.compare(cfg, svy, cen, allv)) if allv else pd.DataFrame()}
    out["all"].insert(1, "in_model", out["all"]["variable"].isin(cfg.covariates)) if not out["all"].empty else None
    out["model"] = out["all"][out["all"]["in_model"]] if not out["all"].empty else pd.DataFrame()
    dom_level = max([k for k in cfg.aggids if k > 0], default=None)
    if cov and dom_level is not None:
        out["model_by_domain"] = _flat(compare.compare(cfg, svy, cen, cov, domain_level=dom_level))
        out["domain_level"] = dom_level
    return out


def _flat(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "flags" in df:
        df["flags"] = df["flags"].apply(lambda f: ", ".join(f) if isinstance(f, (list, tuple)) else (f or ""))
    return df


def prepare(cfg, svy: pd.DataFrame, cen: pd.DataFrame, log: Callable = _no_log, grouped: bool = False) -> dict:
    """Parts of the package that need the census (call before the census is freed). For a run with separate
    models (grouped), only the parts about all the data: each model's folder has its own comparison."""
    pre = {}
    if grouped:
        from . import groups
        try:
            pre["groups"] = groups.groups_table(cfg, svy, cen)
        except Exception as e:  # noqa: BLE001
            log(f"package: groups table skipped ({e})")
    try:
        pre["areas"] = area_codes(cfg, svy, cen, [0] + [k for k in cfg.aggids if k > 0])
    except Exception as e:  # noqa: BLE001  (the package must never fail a run)
        log(f"package: area code table skipped ({e})")
    try:
        from . import areas
        pre["area_cmp"] = areas.compare(cfg, svy, cen)
    except Exception as e:  # noqa: BLE001
        log(f"package: area code comparison skipped ({e})")
    if grouped:
        return pre
    try:
        from . import checks
        pre["checks"] = checks.run_all(cfg, svy, cen)
    except Exception as e:  # noqa: BLE001
        log(f"package: normality, xb and twentile checks skipped ({e})")
    try:
        pre["cmp"] = comparisons(cfg, svy, cen)
    except Exception as e:  # noqa: BLE001
        log(f"package: covariate comparison skipped ({e})")
    try:
        from . import compare
        figs = {}
        for v in [c for c in cfg.covariates if c in svy and c in cen][:40]:
            figs[f"covariate_{v}.svg"] = compare.cdf_svg(cfg, svy, cen, v)
        pre["cmp_figs"] = figs
    except Exception as e:  # noqa: BLE001
        log(f"package: covariate plots skipped ({e})")
    return pre


# ---------------------------------------------------------------- model and assumptions
def jarque_bera(x) -> dict:
    from .diagnostics import moments
    m = moments(x)
    jb = m["n"] * (m["skew"] ** 2 / 6 + m["kurt"] ** 2 / 24) if m["n"] >= 3 else np.nan
    return {**m, "jarque_bera": float(jb), "p_value": float(math.exp(-jb / 2)) if np.isfinite(jb) else np.nan}


def model_parts(cfg, svy: pd.DataFrame, log: Callable = _no_log) -> dict:
    from . import diagnostics, fitmodel
    r = fitmodel.fit(cfg, svy)
    g = r["diag"]
    var = pd.DataFrame([
        ("Households (survey, used in the model)", r["n"]), ("Areas in the survey", r["n_areas"]),
        ("Covariates", r["k"]), ("  household level", r["k_household"]), ("  area level (area means)", r["k_area"]),
        ("R2", r["r2"]), ("Adjusted R2", r["r2_adj"]), ("Variance of area effects (sigma_eta^2)", r["sigma_eta2"]),
        ("Variance of household errors (sigma_eps^2)", r["sigma_eps2"]),
        ("Area share of the residual variance", r["area_share"]),
        ("Welfare variable in logs (lny)", "yes" if cfg.welfare_log else "no"),
        ("Transformation", cfg.transform), ("Method", cfg.method),
        ("Alpha model variables", ", ".join(cfg.zvar) or "none"),
        ("Alpha model: x prediction", ", ".join(cfg.yhat) or "none"),
        ("Alpha model: x squared prediction", ", ".join(cfg.yhat2) or "none")], columns=["item", "value"])
    eta, eps = jarque_bera(g["eta"]), jarque_bera(g["eps"])
    assum = pd.DataFrame([
        {"check": "Area effects: normality", **eta},
        {"check": "Household errors: normality", **eps}])
    assum["reading"] = [
        "close to normal" if abs(d["skew"]) < 0.5 and abs(d["kurt"]) < 1 else "not close to normal: consider a "
        "transformation (step 3)" for d in (eta, eps)]
    hr = g.get("hetero_ratio", np.nan)
    assum = pd.concat([assum, pd.DataFrame([{
        "check": "Heteroskedasticity: spread of household errors, top vs bottom decile of the prediction",
        "n": len(g["eps"]), "skew": np.nan, "kurt": np.nan, "jarque_bera": np.nan, "p_value": np.nan,
        "ratio": hr, "reading": "consider the alpha model (step 3)" if np.isfinite(hr) and (hr > 2 or hr < 0.5)
        else "no strong heteroskedasticity"}])], ignore_index=True)
    figs = {"diagnostics_area_effects.svg": diagnostics.area_effects_svg(g["eta"], g["eta_var"]),
            "diagnostics_predicted_vs_actual.svg": diagnostics.pred_actual_svg(g["yhat"], g["y"]),
            "diagnostics_area_effects_distribution.svg": diagnostics.dist_svg(g["eta"], "Area effects: distribution"),
            "diagnostics_household_errors_distribution.svg": diagnostics.dist_svg(g["eps"],
                                                                                  "Household errors: distribution"),
            "diagnostics_heteroskedasticity.svg": diagnostics.hetero_svg(g["yhat"], g["eps"])}
    js = {"n": r["n"], "n_areas": r["n_areas"], "k": r["k"], "r2": r["r2"], "r2_adj": r["r2_adj"],
          "sigma_eta2": r["sigma_eta2"], "sigma_eps2": r["sigma_eps2"], "area_share": r["area_share"],
          "eta_skew": eta["skew"], "eta_kurt": eta["kurt"], "eps_skew": eps["skew"], "eps_kurt": eps["kurt"],
          "hetero_ratio": hr, "coef": r["coef"].replace({np.nan: None}).to_dict(orient="records")}
    out = {"coef": r["coef"], "variance": var, "assumptions": assum, "figs": figs, "json": js,
           "hints": diagnostics.hints(g, cfg), "warnings": r["warnings"]}
    try:
        from . import stability
        s = stability.check(cfg, svy)
        out["stability"] = s["coef"]
        out["stability_summary"] = pd.DataFrame(
            [{"quantity": k, **v} for k, v in s["summary"].items()] + [{"quantity": "warning", "bias": w}
                                                                       for w in s["warnings"]])
    except Exception as e:  # noqa: BLE001
        log(f"package: stability check skipped ({e})")
    return out


# ---------------------------------------------------------------- estimates
def estimates_by_level(est: pd.DataFrame) -> Dict[int, pd.DataFrame]:
    from . import results
    cols = results.indicator_columns(est)
    out = {}
    for k in results.levels(est):
        e = est[est["level"] == k].copy()
        keep = ["Unit"] + [c for c in ("nHHLDs", "nIndividuals") if c in e]
        t = e[keep].copy()
        for c, label in cols.items():
            se = results.se(e, c)
            t[c] = e[c]
            if se is not None:
                t[f"{c}_se"] = se.to_numpy()
                with np.errstate(divide="ignore", invalid="ignore"):
                    t[f"{c}_cv_%"] = np.where(e[c] != 0, 100 * se.to_numpy() / e[c].abs().to_numpy(), np.nan)
                t[f"{c}_lo95"] = e[c].to_numpy() - 1.96 * se.to_numpy()
                t[f"{c}_hi95"] = e[c].to_numpy() + 1.96 * se.to_numpy()
                if results.is_share(c):
                    t[f"{c}_lo95"] = t[f"{c}_lo95"].clip(lower=0)
                    t[f"{c}_hi95"] = t[f"{c}_hi95"].clip(upper=1)
            if re.fullmatch(r"(?:avg|bm)_fgt0(?:_.+)?", c) and "nIndividuals" in e:
                t[f"{c}_number_poor"] = results.number_poor(e, c).to_numpy()
                if se is not None:
                    t[f"{c}_number_poor_se"] = (se * e["nIndividuals"]).to_numpy()
        out[int(k)] = t
    return out


def _svg(s: str) -> str:
    return s if "xmlns=" in s[:300] else s.replace("<svg ", f"<svg {SVG_NS} ", 1)


# ---------------------------------------------------------------- build
def build(run_dir, cfg, svy: pd.DataFrame, est: pd.DataFrame, pre: Optional[dict] = None,
          log: Callable = _no_log) -> Path:
    """Write results_full.xlsx, model.json and figures/ into the run folder."""
    from . import __version__, results
    run_dir = Path(run_dir)
    pre = pre or {}
    figs: Dict[str, str] = dict(pre.get("cmp_figs", {}))
    sheets: List[tuple] = []
    from .groups import is_grouped
    grouped = is_grouped(cfg)
    try:
        if grouped:
            raise _Skip
        mp = model_parts(cfg, svy, log)
        (run_dir / MODEL_JSON).write_text(json.dumps(mp["json"], indent=2, default=float), encoding="utf-8")
        figs.update(mp["figs"])
    except _Skip:
        mp = {}
    except Exception as e:  # noqa: BLE001
        log(f"package: model part skipped ({e})")
        mp = {}
    cols = results.indicator_columns(est)
    # read me
    info = {}
    try:
        info = json.loads((run_dir / "run_info.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    rows = [("Run", cfg.title), ("Folder", str(run_dir)), ("App version", __version__)]
    rows += [(f"Version: {k}", v) for k, v in info.items()]
    rows += [(f"Setting: {k}", ", ".join(map(str, v)) if isinstance(v, list) else v)
             for k, v in cfg.to_dict().items()]
    rows += [("", ""), ("Sheets", "")] + [(ln.strip().split("  ")[0], ln.strip()[len(ln.strip().split("  ")[0]):].strip())
                                          for ln in __doc__.split("Workbook sheets")[1].split("figures/")[0]
                                          .strip().splitlines()]
    sheets.append(("Read me", pd.DataFrame(rows, columns=["item", "value"])))
    if "area_cmp" in pre:
        ac = pre["area_cmp"]
        sheets.append(("Area codes", ac["table"]))
        if not ac["per_parent"].empty:
            sheets.append(("Area codes per parent", ac["per_parent"]))
        if not ac["mismatch"].empty:
            sheets.append(("Area codes not in census", ac["mismatch"]))
    if "areas" in pre:
        sheets += [("Area codes summary", pre["areas"][0]), ("Area codes by unit", pre["areas"][1])]
    if grouped:
        sheets += models_sheets(run_dir, cfg, pre)
    cmp = pre.get("cmp", {})
    if "all" in cmp:
        sheets.append(("Covariates (all)", cmp["all"]))
    if "model" in cmp:
        m = cmp["model"].copy()
        sheets.append(("Covariates (model)", m))
        if "model_by_domain" in cmp:
            sheets.append((f"Covariates by domain L{cmp['domain_level']}", cmp["model_by_domain"]))
    if "checks" in pre:
        from . import checks as _checks
        ck = pre["checks"]
        figs.update(ck["figs"])
        if mp:
            mp["json"].update(_checks.summary_row(ck))
            (run_dir / MODEL_JSON).write_text(json.dumps(mp["json"], indent=2, default=float), encoding="utf-8")
    if mp:
        sheets += [("Model", mp["coef"]), ("Variance", mp["variance"]), ("Assumptions", mp["assumptions"])]
    if "checks" in pre:
        ck = pre["checks"]
        sheets.append(("Normality", ck["normality"]))
        if "xb" in ck:
            sheets.append(("xb check", ck["xb"]["table"]))
        sheets.append(("Twentile check", ck["twentile"]))
        notes = [("hint", h) for h in mp["hints"]] + [("rule of thumb", w) for w in mp["warnings"]]
        if notes:
            sheets.append(("Model notes", pd.DataFrame(notes, columns=["kind", "note"])))
        if "stability" in mp:
            sheets.append(("Stability", pd.concat([mp["stability"], pd.DataFrame([{}]), mp["stability_summary"]],
                                                  ignore_index=True)))
    rc = None
    try:
        rc = results.rep_comparison(cfg, est)
        if not rc.empty:
            sheets.append(("Survey vs model", rc))
            for (c, k), _g in rc.groupby(["column", "level"]):
                if len(_g) > 1:
                    figs[f"survey_vs_model_{c}_L{k}.svg"] = results.rep_svg(rc, c, k, cols.get(c, c))
    except Exception as e:  # noqa: BLE001
        log(f"package: survey vs model comparison skipped ({e})")
    for k, t in estimates_by_level(est).items():
        sheets.append((f"Estimates L{k}", t))
    # direct vs model and maps
    for k in results.levels(est):
        for c, label in cols.items():
            if results.parse_indicator(c) is None:
                continue
            try:
                d = results.direct_estimates(cfg, est, c, k)
                if d["direct_se"].notna().any():
                    sheets.append((f"Direct {c[:18]} L{k}", d))
                    figs[f"direct_vs_model_{c}_L{k}.svg"] = results.direct_svg(d, results.is_share(c), label)
            except Exception as e:  # noqa: BLE001
                log(f"package: direct estimates {c} level {k} skipped ({e})")
        for c, label in cols.items():
            try:
                figs[f"estimates_{c}_L{k}.svg"] = results.caterpillar_svg(est, c, k, label)
            except Exception:  # noqa: BLE001
                pass
    if cfg.boundary_path and cfg.boundary_id:
        for k in results.levels(est):
            if k < cfg.boundary_level:
                continue
            for c, label in cols.items():
                for meas in ("estimate", "cv") + (("number",) if re.fullmatch(r"(?:avg|bm)_fgt0(?:_.+)?", c) else ()):
                    try:
                        figs[f"map_{c}_L{k}_{meas}.svg"] = results.map_svg(est, cfg, c, k, measure=meas,
                                                                           label=label)[0]
                    except Exception as e:  # noqa: BLE001
                        log(f"package: map {c} level {k} ({meas}) skipped ({e})")
                        break
    p = run_dir / "profiles.csv"
    if p.exists():
        sheets.append(("Profiles", pd.read_csv(p)))
    try:
        from . import report
        report.build(run_dir, cfg, est, pre, mp, figs, rc, info)
    except Exception as e:  # noqa: BLE001
        log(f"package: report not written ({e})")
    # write
    fd = run_dir / FIGURES
    fd.mkdir(exist_ok=True)
    for name, svg in figs.items():
        (fd / name).write_text(_svg(svg), encoding="utf-8")
    out = run_dir / WORKBOOK
    used = set()
    with pd.ExcelWriter(out) as xw:
        for name, df in sheets:
            n = name[:31]
            i = 2
            while n in used:
                n = f"{name[:28]}_{i}"
                i += 1
            used.add(n)
            df.to_excel(xw, sheet_name=n, index=False)
            ws = xw.sheets[n]
            for j, col in enumerate(df.columns, start=1):       # readable column widths
                w = max([len(str(col))] + [len(str(v)) for v in df[col].head(200)])
                ws.column_dimensions[ws.cell(row=1, column=j).column_letter].width = min(max(10, w + 2), 60)
            ws.freeze_panes = "B2"
    log(f"results package: {out.name} ({len(sheets)} sheets), {len(figs)} figures")
    return out


def ensure(run_dir) -> Path:
    """Build the package for a finished run that does not have one yet (runs before version 0.8)."""
    from .config import RunConfig
    from .data import read_table
    from .prep import prepare as prep_data
    from . import results
    run_dir = Path(run_dir)
    if (run_dir / WORKBOOK).exists():
        return run_dir / WORKBOOK
    cfg = RunConfig.load(run_dir / "config.yml")
    svy, cen = prep_data(cfg, read_table(cfg.survey_path), read_table(cfg.census_path))
    pre = prepare(cfg, svy, cen)
    del cen
    return build(run_dir, cfg, svy, results.load(run_dir), pre)


EXCLUDE = {"status.json", "worker_stdout.txt", "STOP"}


def zip_run(run_dir, dest) -> Path:
    """The run folder as a zip, without large working files (census.wbsae, draws unless kept)."""
    import zipfile
    run_dir, dest = Path(run_dir), Path(dest)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(run_dir.rglob("*")):
            if f.is_file() and f.name not in EXCLUDE and f.suffix != ".wbsae":
                z.write(f, f"{run_dir.name}/{f.relative_to(run_dir).as_posix()}")
    return dest
