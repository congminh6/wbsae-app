"""The estimation methods the app offers, and how a run configuration becomes one wbsae call.

`call_spec` is the single translation from a RunConfig to a function call. The worker executes it
and `codegen` prints it as Python, R or Stata, so the scripts shown to users are, by construction,
what the app ran.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

PW = "_wbsae_pw"     # census weight built by the app: household size x expansion factor (or 1 x factor)
WBM = "_wbsae_wbm"   # survey person weight for benchmarking: sampling weight x household size


@dataclass(frozen=True)
class Method:
    id: str
    label: str
    py: str              # wbsae (Python) function
    r: str               # wbsae (R) function
    stata: str           # Stata command
    transforms: Tuple[str, ...]
    reps: str            # "mcbs" (mcrep + bsrep) or "rep"
    zvar: bool           # alpha model for heteroskedastic errors
    weight_kw: str       # keyword for survey weights in Python / R
    appendsvy: bool
    twofold: bool        # reml2: subarea + number of area digits
    errors: bool = False  # eta / epsilon distributions (ELL)
    benchmark: bool = False  # benchmarking to direct survey estimates
    ydump: bool = False      # can save the simulated welfare (ydump, addvars)
    note: str = ""


METHODS: Dict[str, Method] = {m.id: m for m in [
    Method("h3", "CensusEB, Henderson III fit (sae sim h3)", "sim_h3", "sae_sim_h3", "sae sim h3",
           ("none", "log", "bcox", "lnskew", "lnskew_w"), "mcbs", True, "weights", False, False, benchmark=True, ydump=True,
           note="Corral, Molina and Nguyen (2021). Recommended default."),
    Method("elleb", "CensusEB, ELL fit (sae sim elleb)", "sim_elleb", "sae_sim_elleb", "sae sim elleb",
           ("none", "log", "bcox", "lnskew", "lnskew_w"), "mcbs", True, "weights", False, False, benchmark=True,
           ydump=True),
    Method("reml", "EB, one-fold nested error, REML (sae sim reml)", "sim_reml", "sae_sim_reml", "sae sim reml",
           ("none", "log", "bcox", "lnskew"), "mcbs", False, "pwsurvey", True, False,
           note="Molina and Rao (2010)."),
    Method("reml2", "CensusEB, two-fold nested error, REML (sae sim reml2)", "sim_reml2", "sae_sim_reml2",
           "sae sim reml2", ("none", "log", "bcox", "lnskew"), "mcbs", False, "pwsurvey", True, True,
           note="Marhuenda et al. (2017): area and subarea effects."),
    Method("ell", "ELL / PovMap (sae sim ell)", "sim_ell", "sae_sim_ell", "sae sim ell",
           ("none", "log"), "rep", True, "weights", False, False, errors=True, ydump=True,
           note="Elbers, Lanjouw and Lanjouw (2003). Standard errors, not MSE."),
]}

TRANSFORMS = {
    "none": "None: model the welfare variable as it is",
    "log": "Log: model ln(welfare) (for welfare in levels)",
    "bcox": "Box-Cox, zero skewness (bcox)",
    "lnskew": "Log-shift, zero skewness (lnskew)",
    "lnskew_w": "Log-shift, weighted zero skewness (lnskew_w)",
}
LNY = "_wbsae_lny"      # ln(welfare), made by prep.prepare for the "log" transformation


def model_var(cfg) -> str:
    """The survey column the model is fitted on: the welfare variable, or ln(welfare) for "log"."""
    return LNY if cfg.transform == "log" and not cfg.welfare_log else cfg.welfare


def scale_flags(cfg) -> Dict[str, bool]:
    """wbsae / sae options for the welfare scale and the transformation (lny, bcox, lnskew, lnskew_w).
    lny says the dependent variable is ln(welfare); Box-Cox and log-shift apply to that variable."""
    f: Dict[str, bool] = {}
    if cfg.welfare_log or cfg.transform == "log":
        f["lny"] = True
    if cfg.transform in ("bcox", "lnskew", "lnskew_w"):
        f[cfg.transform] = True
    return f


def on_log_scale(cfg) -> bool:
    """The model's dependent variable is ln(welfare) with no further transformation."""
    return cfg.transform in ("none", "log") and bool(cfg.welfare_log or cfg.transform == "log")

INDICATORS = {
    "fgt0": "Poverty headcount (FGT0)", "fgt1": "Poverty gap (FGT1)", "fgt2": "Poverty severity (FGT2)",
    "gini": "Gini", "ge0": "GE(0)", "ge1": "GE(1)", "ge2": "GE(2)",
}
FGT = {"fgt0", "fgt1", "fgt2"}


def census_pw(cfg) -> str:
    """Census weight: household size for household rows; built by the app (PW) when rows are persons or
    the census is a sample with an expansion factor."""
    if cfg.census_rows == "household" and not cfg.census_weight:
        return cfg.hhsize
    return PW


def alpha_vars(cfg) -> List[str]:
    """Variables of the alpha model (zvar, yhat, yhat2; '_one' is the prediction itself)."""
    return [v for v in list(cfg.zvar) + list(cfg.yhat) + list(cfg.yhat2) if v != "_one"]


def use_benchmark(cfg) -> bool:
    return METHODS[cfg.method].benchmark and cfg.benchmark_level is not None and bool(cfg.survey_weight)


def use_draws(cfg) -> bool:
    return METHODS[cfg.method].ydump and (cfg.save_draws or bool(cfg.profile_vars))


def census_varlist(cfg) -> List[str]:
    """Variables stored in the .wbsae census file."""
    v = list(cfg.covariates) + [z for z in alpha_vars(cfg) if z not in cfg.covariates]
    v.append(census_pw(cfg))
    if cfg.plinevar:
        v.append(cfg.plinevar)
    if use_draws(cfg):
        v += list(cfg.profile_vars)
    return list(dict.fromkeys(v))


def call_spec(cfg, census_file: str = "census.wbsae",
              draws_file: str = "draws.wbsae") -> Tuple[str, List[Any], Dict[str, Any]]:
    """(method id, positional args after the data, keyword args) of the wbsae simulation call."""
    m = METHODS[cfg.method]
    args: List[Any] = [model_var(cfg), list(cfg.covariates), cfg.area]
    if m.twofold:
        args.append(int(cfg.reml2_area_digits))
    kw: Dict[str, Any] = {"matin": census_file, "pwcensus": census_pw(cfg), "uniqid": cfg.uniqid}
    if m.reps == "mcbs":
        kw["mcrep"], kw["bsrep"] = int(cfg.mcrep), int(cfg.bsrep)
    else:
        kw["rep"] = int(cfg.rep)
        kw["eta"], kw["epsilon"] = cfg.eta, cfg.epsilon
    kw["indicators"] = list(cfg.indicators)
    kw["aggids"] = [int(a) for a in cfg.aggids]
    if FGT & set(cfg.indicators):
        if cfg.plinevar:
            kw["plinevar"] = cfg.plinevar
        else:
            kw["plines"] = [float(p) for p in cfg.plines]
    kw.update(scale_flags(cfg))
    if cfg.survey_weight:
        kw[m.weight_kw] = cfg.survey_weight
    if m.zvar:
        for k in ("zvar", "yhat", "yhat2"):
            if getattr(cfg, k):
                kw[k] = list(getattr(cfg, k))
    if m.appendsvy and cfg.appendsvy:
        kw["appendsvy"] = True
    if use_benchmark(cfg):
        kw["benchmarklevel"] = int(cfg.benchmark_level)
        kw["bmindicator"] = [b.upper() for b in cfg.benchmark_indicators]
        kw["wbm"] = WBM
    if use_draws(cfg):
        kw["ydump"] = draws_file
        add = list(cfg.profile_vars) + ([cfg.plinevar] if cfg.plinevar else [])
        if add:
            kw["addvars"] = list(dict.fromkeys(add))
    kw["seed"] = int(cfg.seed)
    return m.id, args, kw
