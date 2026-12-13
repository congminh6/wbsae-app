"""Simulated example data (survey, census, boundaries) for trying the app and for training.

400 areas (codes 1RRAA: 40 regions x 10 areas), about 50 households each. Log welfare depends on
household education, electricity, rooms, household size, urban location and the area's
electricity coverage, plus an area effect and a household error. 70% of areas are in the survey
(10 households each). `water` is deliberately defined differently in the survey and the census
(the survey counts a shared tap as piped), so the covariate comparison has something to find.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import RunConfig


def make_population(n_regions: int = 40, areas_per_region: int = 10, hh_per_area: int = 50,
                    seed: int = 734137) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    hid = 0
    for r in range(1, n_regions + 1):
        reg_dev = rng.normal(0, 0.6)
        for a in range(1, areas_per_region + 1):
            code = 10000 + r * 100 + a
            urban = int(rng.random() < 0.3)
            n = int(rng.integers(int(hh_per_area * 0.6), int(hh_per_area * 1.4)))
            p_elec = 1 / (1 + np.exp(-(reg_dev + 1.5 * urban + rng.normal(0, 0.8))))
            eta = rng.normal(0, 0.15)
            for _ in range(n):
                hid += 1
                rows.append((code, hid, urban, p_elec, eta))
    df = pd.DataFrame(rows, columns=["HID", "hhid", "urban", "p_elec", "eta"])
    N = len(df)
    df["hhsize"] = rng.integers(1, 9, N).astype(float)
    df["educ"] = np.clip(np.round(rng.normal(5 + 3 * df["urban"], 3.5)), 0, 16)
    df["elec"] = (rng.random(N) < df["p_elec"]).astype(float)
    df["rooms"] = np.clip(np.round(rng.normal(2 + 0.12 * df["hhsize"] + 0.6 * df["elec"], 1)), 1, 8)
    df["roof"] = rng.choice([1, 2, 3, 4], N, p=[0.45, 0.3, 0.2, 0.05]).astype(float)
    piped = (rng.random(N) < 0.25 + 0.4 * df["urban"]).astype(float)
    shared = (rng.random(N) < 0.15).astype(float)
    df["water"] = piped                                     # census: own piped water only
    df["_water_svy"] = np.maximum(piped, shared)            # survey: shared tap also counted
    elec_share = df.groupby("HID")["elec"].transform("mean")
    lny = (2.35 + 0.055 * df["educ"] + 0.22 * df["elec"] + 0.09 * df["rooms"] - 0.075 * df["hhsize"]
           + 0.25 * df["urban"] + 0.45 * elec_share + 0.05 * (df["roof"] == 1) + df["eta"]
           + rng.normal(0, 0.42, N))
    df["Y"] = lny
    df["E_Y"] = np.exp(lny)
    return df.drop(columns=["p_elec", "eta"])


def make_demo(folder, n_obs: int = 20000, seed: int = 734137) -> RunConfig:
    """Write survey.csv, census.csv and areas.geojson to `folder`; return settings that run on them."""
    from .geo import demo_boundaries

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    hh_per_area = max(10, int(round(n_obs / 400)))
    pop = make_population(hh_per_area=hh_per_area, seed=seed)
    rng = np.random.default_rng(seed + 1)
    areas = np.sort(pop["HID"].unique())
    sampled = set(rng.choice(areas, size=int(0.7 * len(areas)), replace=False))
    parts = []
    for code, g in pop[pop["HID"].isin(sampled)].groupby("HID"):
        take = g.sample(n=min(10, len(g)), random_state=int(code))
        parts.append(take.assign(weights=len(g) / len(take)))
    svy = pd.concat(parts)
    svy["water"] = svy["_water_svy"]
    keep = ["HID", "hhid", "Y", "E_Y", "educ", "elec", "rooms", "hhsize", "urban", "roof", "water"]
    svy[keep + ["weights"]].to_csv(folder / "survey.csv", index=False)
    pop[[c for c in keep if c not in ("Y", "E_Y")]].to_csv(folder / "census.csv", index=False)
    demo_boundaries(folder / "areas.geojson")
    pline = float(np.quantile(pop["E_Y"], 0.25))
    return RunConfig(title="Demo (simulated data)", survey_path=str(folder / "survey.csv"),
                     census_path=str(folder / "census.csv"), census_rows="household", welfare="Y",
                     area="HID", uniqid="hhid", survey_weight="weights", hhsize="hhsize", survey_hhsize="hhsize",
                     covariates=["educ", "elec", "rooms", "hhsize", "urban"], method="h3", welfare_log=True,
                     area_levels=[{"name": "area", "drop": 0}, {"name": "region", "drop": 2},
                                  {"name": "national", "drop": 4}], rep_level=2,
                     indicators=["fgt0", "fgt1"], plines=[round(pline, 2)], aggids=[0, 2, 4], mcrep=50, bsrep=50,
                     boundary_path=str(folder / "areas.geojson"), boundary_id="HID", boundary_level=0)
