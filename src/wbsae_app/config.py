"""RunConfig: every setting of one model run, saved as YAML in the run's folder.

The UI fills it, `readiness` checks it, the worker runs from it and `codegen` turns it into
Python / R / Stata scripts. Loading a saved file restores a run exactly.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import List, Optional

import yaml

from . import __version__

SCHEMA = 1


@dataclass
class RunConfig:
    title: str = ""
    engine: str = "python"                 # "python"; "r" planned
    # 1. data
    survey_path: str = ""
    census_path: str = ""
    census_rows: str = "household"         # "household" or "person": what one census row is
    # 2. variables
    welfare: str = ""                      # survey: welfare per capita (dependent variable)
    area: str = ""                         # both files: numeric hierarchical area code
    area_build: Optional[dict] = None      # build the code from part columns (areas.py): name, prefix, parts
    area_levels: List[dict] = field(default_factory=list)   # [{"name": "district", "drop": 0}, ...]
    rep_level: Optional[int] = None        # survey-representative level (digits dropped)
    group_level: Optional[int] = None      # level of the model groups (separate models), None = national
    models: List[dict] = field(default_factory=list)   # separate models (groups.py): name, units + own settings
    subset: Optional[dict] = None          # internal: one model's data ({"level": k, "units": [...]})
    crosswalk_path: Optional[str] = None   # optional file: survey area code -> census area code
    crosswalk_from: Optional[str] = None   # its survey-code column
    crosswalk_to: Optional[str] = None     # its census-code column
    uniqid: str = ""                       # census: unique household (or person) id
    survey_weight: Optional[str] = None    # survey: sampling weight
    hhsize: Optional[str] = None           # census: household size (household rows only)
    census_weight: Optional[str] = None    # census: expansion factor when the census file is a sample
    survey_hhsize: Optional[str] = None    # survey: household size (direct estimates, benchmarking)
    survey_cluster: Optional[str] = None   # survey: primary sampling unit (direct-estimate SEs, comparison)
    covariates: List[str] = field(default_factory=list)
    plinevar: Optional[str] = None         # census: poverty line variable (instead of fixed lines)
    area_means: List[str] = field(default_factory=list)  # census variables averaged by area -> <var>_m<level>
    area_means_level: int = 0              # digits dropped from the area code for those averages
    area_means_levels: List[int] = field(default_factory=list)   # more levels for the same averages
    # maps (optional): boundary file, its area code column, and the level of those codes
    boundary_path: Optional[str] = None    # .geojson / .shp / .zip
    boundary_id: Optional[str] = None
    boundary_level: int = 0                # digits dropped from the area code in the boundary file
    # 3. model
    method: str = "h3"
    welfare_log: bool = False              # the welfare variable is already in logs (sae: lny)
    transform: str = "none"                # none | log | bcox | lnskew | lnskew_w (see methods.TRANSFORMS)
    zvar: List[str] = field(default_factory=list)
    yhat: List[str] = field(default_factory=list)    # alpha model: variables x linear prediction
    yhat2: List[str] = field(default_factory=list)   # alpha model: variables x squared prediction
    reml2_area_digits: int = 2
    eta: str = "normal"
    epsilon: str = "normal"
    selection_method: str = "sae_auto"             # sae_auto | stepwise_backward | stepwise_forward |
                                                   # aic_backward | aic_forward | vselect_best | vselect_forward | vselect_backward
    selection_pr: float = 5.0                      # significance threshold in percent
    selection_vif: float = 5.0                     # maximum candidate VIF
    selection_metric: str = "aic"                  # best-subset ranking criterion
    selection_history: Optional[dict] = None       # inputs and result of the last applied selection
    comparison_level: Optional[int] = None         # digits dropped for the optional domain comparison
    # 4. simulation and indicators
    indicators: List[str] = field(default_factory=lambda: ["fgt0", "fgt1", "fgt2"])
    plines: List[float] = field(default_factory=list)
    aggids: List[int] = field(default_factory=lambda: [0])
    mcrep: int = 100
    bsrep: int = 100
    rep: int = 100
    appendsvy: bool = False
    benchmark_level: Optional[int] = None  # CensusEB: benchmark to direct survey estimates at this level
    benchmark_indicators: List[str] = field(default_factory=lambda: ["fgt0"])   # "fgt0", "mean"
    save_draws: bool = False               # keep the simulated welfare of every census household (draws.wbsae)
    profile_vars: List[str] = field(default_factory=list)   # census categorical variables for poverty profiles
    seed: int = 20261106

    # ---- YAML ----
    def to_dict(self) -> dict:
        d = {"schema": SCHEMA, "app_version": __version__}
        d.update(dataclasses.asdict(self))
        return d

    def to_yaml(self) -> str:
        return yaml.safe_dump(self.to_dict(), sort_keys=False, allow_unicode=True)

    def save(self, path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(self.to_yaml(), encoding="utf-8")
        return p

    @classmethod
    def from_dict(cls, d: dict) -> "RunConfig":
        d = dict(d or {})
        d.pop("app_version", None)
        schema = d.pop("schema", SCHEMA)
        if schema > SCHEMA:
            raise ValueError(f"configuration schema {schema} is newer than this app ({SCHEMA}); update the app")
        names = {f.name for f in dataclasses.fields(cls)}
        unknown = sorted(set(d) - names)
        if unknown:
            raise ValueError(f"unknown settings in configuration: {', '.join(unknown)}")
        if d.get("transform") == "lny":          # before 0.9: "lny" was one of the transformations
            d["transform"], d["welfare_log"] = "none", True
        cfg = cls(**d)
        cfg.normalize()
        return cfg

    @classmethod
    def load(cls, path) -> "RunConfig":
        """Read a settings file. Relative data paths are taken from the settings file's folder."""
        cfg = cls.from_dict(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
        base = Path(path).resolve().parent
        for k in ("survey_path", "census_path", "boundary_path", "crosswalk_path"):
            v = getattr(cfg, k)
            if v and not Path(v).is_absolute() and not PureWindowsPath(v).is_absolute():
                setattr(cfg, k, str(base / v))
        return cfg

    def normalize(self) -> "RunConfig":
        """Coerce types and empty strings (UI inputs arrive as strings / tuples)."""
        for k in ("survey_weight", "hhsize", "plinevar", "boundary_path", "boundary_id", "census_weight",
                  "survey_hhsize", "survey_cluster", "crosswalk_path", "crosswalk_from", "crosswalk_to"):
            if not getattr(self, k):
                setattr(self, k, None)
        self.covariates = [c for c in self.covariates if c]
        self.zvar = [z for z in self.zvar if z]
        self.yhat = [z for z in self.yhat if z]
        self.yhat2 = [z for z in self.yhat2 if z]
        self.area_means = [v for v in self.area_means if v]
        self.benchmark_indicators = [b for b in self.benchmark_indicators if b]
        self.profile_vars = [v for v in self.profile_vars if v]
        for k in ("rep_level", "group_level", "comparison_level"):
            v = getattr(self, k)
            setattr(self, k, None if v in ("", None) else int(v))
        from .groups import normalize_models
        self.models = normalize_models(self.models)
        if self.subset:
            self.subset = {"level": int(self.subset["level"]), "units": [int(u) for u in self.subset["units"]]}
        self.area_means_levels = sorted({int(x) for x in (self.area_means_levels or [])} - {int(self.area_means_level)})
        self.area_levels = [{"name": str(x.get("name") or ""), "drop": int(x["drop"])}
                            for x in (self.area_levels or []) if str(x.get("drop", "")).strip() != ""]
        if self.area_build:
            b = dict(self.area_build)
            b["prefix"] = int(b.get("prefix") or 0)
            b["parts"] = [{"label": str(p.get("label") or ""), "digits": int(p.get("digits") or 0),
                           "survey": p.get("survey") or "", "census": p.get("census") or ""}
                          for p in b.get("parts", [])]
            b["parts"] = [p for p in b["parts"] if p["digits"] > 0 and p["survey"] and p["census"]]
            self.area_build = b if b["parts"] else None
        if self.benchmark_level in ("", None):
            self.benchmark_level = None
        else:
            self.benchmark_level = int(self.benchmark_level)
        self.welfare_log = bool(self.welfare_log)
        if self.transform == "lny":
            self.transform, self.welfare_log = "none", True
        self.indicators = [i for i in self.indicators if i]
        self.plines = [float(p) for p in self.plines]
        self.aggids = sorted({int(a) for a in self.aggids})
        for k in ("mcrep", "bsrep", "rep", "seed", "reml2_area_digits", "boundary_level", "area_means_level"):
            setattr(self, k, int(getattr(self, k)))
        return self


def parse_numbers(text: str, kind=float) -> list:
    """'16, 24.5 30' -> [16.0, 24.5, 30.0]. Raises ValueError on anything else."""
    parts = [p for p in str(text or "").replace(";", " ").replace(",", " ").split() if p]
    return [kind(p) for p in parts]
