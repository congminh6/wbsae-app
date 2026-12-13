"""Build the Albania example: real municipal boundaries, simulated survey and census.

    uv run --with "shapely>=2.1" python scripts/make_albania_example.py <polbnda_alb.shp> example_data_albania

Input: Global Map Albania municipalities (polbnda_alb.shp, 61 municipalities of the 2015 reform, with
2011 population). Output: municipality and county shapefiles, a 10% census sample with expansion
weights, a two-stage clustered survey, a lookup table, settings and a README. Only the boundaries,
names and municipal population totals are real; every household record is simulated.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapefile
import shapely
from shapely.geometry import MultiPolygon, Polygon, shape
from shapely.ops import orient

SEED = 2011
NAT_POP_2011 = 2_800_138                        # Albania census 2011
CENSUS_SHARE = 0.10                             # census microdata: 1-in-10 household sample
HH_PER_PSU = 8
N_PSU = 720
PLINE = 4891.0                                  # lek per person per month
TARGET_HEADCOUNT = 0.14

# ISO 3166-2:AL county codes; the shapefile names counties by their seat (Peshkopi = Diber)
COUNTY = {"Berat": (1, "Berat"), "Peshkopi": (2, "Diber"), "Durres": (3, "Durres"), "Elbasan": (4, "Elbasan"),
          "Fier": (5, "Fier"), "Gjirokaster": (6, "Gjirokaster"), "Korce": (7, "Korce"), "Kukes": (8, "Kukes"),
          "Lezhe": (9, "Lezhe"), "Shkoder": (10, "Shkoder"), "Tirane": (11, "Tirane"), "Vlore": (12, "Vlore")}
# county effect on log welfare: poorer north-east, better-off Tirana and coast (stylised)
COUNTY_EFFECT = {1: -0.04, 2: -0.20, 3: 0.08, 4: -0.06, 5: -0.01, 6: 0.05, 7: 0.0, 8: -0.26, 9: -0.06,
                 10: -0.09, 11: 0.17, 12: 0.06}
URBAN = {"Tirane": .86, "Durres": .80, "Vlore": .80, "Sarande": .78, "Gjirokaster": .74, "Korce": .70,
         "Kamez": .72, "Elbasan": .64, "Shkoder": .64, "Berat": .62, "Fier": .56, "Kavaje": .55, "Kucove": .56,
         "Patos": .55, "Delvine": .50, "Polican": .50, "Pogradec": .46, "Permet": .46, "Tepelene": .44,
         "Kukes": .45, "Kurbin": .45, "Lushnje": .40, "Lezhe": .36, "Kruje": .36, "Shijak": .36, "Mat": .30,
         "Puke": .30, "Gramsh": .30, "Cerriik": .30, "Peqin": .30, "Mallakaster": .28, "Roskovec": .28,
         "Himare": .28, "Diber": .25, "Librazhd": .22, "Bulqize": .25, "Kelcyre": .30, "Memaliaj": .30,
         "Kolonje": .30, "Selenice": .20, "Ura Vajgurore": .35, "Vore": .40, "Rrogozhine": .30}
DEFAULT_URBAN = .18
NAME_FIX = {"Cerriik": "Cerrik"}


def read_municipalities(path):
    r = shapefile.Reader(str(path))
    parts = {}
    for s, rec in zip(r.shapes(), r.iterRecords()):
        key = (rec["nam"], rec["laa"])
        geom = shape(s.__geo_interface__)
        parts.setdefault(key, {"geoms": [], "pop": int(rec["pop"])})["geoms"].append(geom)
    rows = []
    for (cty, muni), v in parts.items():
        g = shapely.union_all(v["geoms"])
        rows.append({"county_seat": cty, "muni_raw": muni, "pop2011": v["pop"], "geometry": g})
    df = pd.DataFrame(rows)
    # Sarande's population in the source equals Finiq's (7,284): take the national remainder instead
    rest = NAT_POP_2011 - df.loc[df.muni_raw != "Sarande", "pop2011"].sum()
    df.loc[df.muni_raw == "Sarande", "pop2011"] = int(rest)
    df["county"] = df.county_seat.map(lambda c: COUNTY[c][0])
    df["county_name"] = df.county_seat.map(lambda c: COUNTY[c][1])
    df["municipality"] = df.muni_raw.map(lambda m: NAME_FIX.get(m, m))
    df = df.sort_values(["county", "municipality"]).reset_index(drop=True)
    df["muni_no"] = df.groupby("county").cumcount() + 1
    df["HID"] = 10000 + df.county * 100 + df.muni_no            # 1CCMM: same length everywhere
    df["urban_share"] = df.muni_raw.map(lambda m: URBAN.get(m, DEFAULT_URBAN))
    return df


def simplify(geoms, tol=0.0015):
    """Lighter outlines that still share their borders (no gaps or overlaps between municipalities)."""
    return list(shapely.coverage_simplify(np.array(geoms, dtype=object), tol))


def write_shp(stem: Path, geoms, records, fields):
    with shapefile.Writer(str(stem), shapeType=shapefile.POLYGON, encoding="utf-8") as w:
        for name, typ, size, dec in fields:
            w.field(name, typ, size, dec)
        for g, rec in zip(geoms, records):
            polys = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
            rings = []
            for p in polys:
                p = orient(p, sign=-1.0)                    # shapefile: outer rings clockwise
                rings.append([tuple(c) for c in p.exterior.coords])
                rings += [[tuple(c) for c in h.coords] for h in p.interiors]
            w.poly(rings)
            w.record(*rec)
    stem.with_suffix(".prj").write_text(
        'GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],'
        'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]', encoding="ascii")
    stem.with_suffix(".cpg").write_text("UTF-8", encoding="ascii")


def bern(rng, z):
    return (rng.random(len(z)) < 1 / (1 + np.exp(-z))).astype(np.int8)


def make_population(m: pd.DataFrame, rng) -> pd.DataFrame:
    """Every household in the country (about 750,000), grouped in enumeration areas of ~100 households."""
    m = m.copy()
    m["muni_eff"] = rng.normal(0, 0.08, len(m))         # unobserved municipal effect on welfare
    m["muni_dev"] = rng.normal(0, 0.35, len(m))         # municipal development level (drives services)
    blocks = []
    hid0 = 0
    for r in m.itertuples():
        for urb in (1, 0):
            persons = r.pop2011 * (r.urban_share if urb else 1 - r.urban_share)
            mean_size = (3.45 if r.county == 11 else 3.7) if urb else 4.3
            n = max(1, int(round(persons / mean_size)))
            hhsize = 1 + rng.poisson(mean_size - 1, n)
            hhsize = np.minimum(hhsize, 14)
            n_ea = max(1, int(round(n / 100)))
            ea = np.sort(rng.integers(0, n_ea, n))
            blocks.append(pd.DataFrame({
                "HID": r.HID, "county": r.county, "urban": urb, "hhsize": hhsize,
                "ea": r.HID * 10000 + urb * 5000 + ea + 1,          # 1CCMM U EEE
                "c_eff": COUNTY_EFFECT[r.county], "m_eff": r.muni_eff, "m_dev": r.muni_dev}))
            hid0 += n
    pop = pd.concat(blocks, ignore_index=True)
    N = len(pop)
    ea_ids, ea_idx = np.unique(pop["ea"].to_numpy(), return_inverse=True)
    ea_eff = rng.normal(0, 0.07, len(ea_ids))[ea_idx]   # cluster effect below the municipality
    ea_dev = rng.normal(0, 0.30, len(ea_ids))[ea_idx]
    u, s = pop["urban"].to_numpy(), pop["hhsize"].to_numpy()
    dev = 1.2 * pop["c_eff"].to_numpy() + pop["m_dev"].to_numpy() + ea_dev   # area development
    wealth = rng.normal(0, 1, N)                                              # household (unobserved)

    pop["children"] = rng.binomial(np.maximum(s - 1, 0), np.where(u == 1, 0.26, 0.31))
    adults = s - pop["children"].to_numpy()
    pop["elderly"] = rng.binomial(adults, 0.13)
    pop["head_age"] = np.clip(np.round(rng.normal(52, 13, N) + 3 * (pop["elderly"] > 0)), 20, 92).astype(int)
    pop["head_female"] = bern(rng, np.where(u == 1, -1.4, -1.9) + 0.03 * (pop["head_age"] - 52))
    z = 0.55 * wealth + rng.normal(0, 0.75, N) + 0.8 * u + 0.5 * dev - 0.02 * (pop["head_age"].to_numpy() - 52)
    cuts = np.array([-1.0, 0.35, 1.45])
    pop["head_educ"] = 1 + (z[:, None] > cuts[None, :]).sum(1)      # 1 primary, 2 basic, 3 secondary, 4 university
    pop["n_employed"] = rng.binomial(np.maximum(adults - pop["elderly"].to_numpy(), 0),
                                     np.clip(0.33 + 0.06 * u + 0.05 * (pop["head_educ"].to_numpy() - 2), 0.05, 0.9))
    pop["rooms"] = np.clip(np.round(rng.normal(2.2 + 0.22 * s + 0.25 * wealth - 0.2 * u, 0.9)), 1, 10).astype(int)
    pop["water_in"] = bern(rng, 0.6 + 2.0 * u + 1.6 * dev + 0.4 * wealth)       # piped water in the dwelling
    pop["toilet"] = bern(rng, 0.9 + 2.2 * u + 1.3 * dev + 0.4 * wealth)         # flush toilet inside
    pop["car"] = bern(rng, -1.4 + 0.3 * u + 0.6 * dev + 0.9 * wealth + 0.25 * (pop["n_employed"].to_numpy() > 0))
    pop["washer"] = bern(rng, 0.4 + 1.3 * u + 0.9 * dev + 0.7 * wealth)
    pcomp = -2.2 + 1.2 * u + 0.8 * dev + 1.0 * wealth + 0.5 * (pop["head_educ"].to_numpy() >= 3)
    pop["computer"] = bern(rng, pcomp)
    # the survey is a year later and also counts tablets: more households report one
    pop["_computer_svy"] = np.maximum(pop["computer"].to_numpy(), bern(rng, pcomp - 1.3))

    ed = pop["head_educ"].to_numpy()
    lny = (0.12 * wealth + 0.07 * (ed == 2) + 0.18 * (ed == 3) + 0.38 * (ed == 4)
           - 0.085 * s + 0.07 * pop["n_employed"].to_numpy() - 0.15 * pop["children"].to_numpy() / s
           + 0.05 * pop["rooms"].to_numpy() / s * 3 + 0.12 * u + 0.14 * pop["water_in"].to_numpy()
           + 0.08 * pop["toilet"].to_numpy() + 0.22 * pop["car"].to_numpy() + 0.10 * pop["washer"].to_numpy()
           + 0.17 * pop["computer"].to_numpy() - 0.06 * pop["head_female"].to_numpy()
           + pop["c_eff"].to_numpy() + pop["m_eff"].to_numpy() + ea_eff)
    eps = rng.normal(0, 1, N) * (0.46 - 0.04 * u)
    base = lny + eps
    # intercept so that TARGET_HEADCOUNT of people are below the line
    w = s.astype(float)
    order = np.argsort(base)
    cum = np.cumsum(w[order]) / w.sum()
    q = base[order][np.searchsorted(cum, TARGET_HEADCOUNT)]
    pop["lnpcexp"] = base - q + np.log(PLINE)
    pop["pcexp"] = np.round(np.exp(pop["lnpcexp"]), 0)
    pop["lnpcexp"] = np.log(pop["pcexp"])
    pop["educ_basic"] = (ed == 2).astype(np.int8)
    pop["educ_sec"] = (ed == 3).astype(np.int8)
    pop["educ_univ"] = (ed == 4).astype(np.int8)
    pop["sh_child"] = np.round(pop["children"] / pop["hhsize"], 4)
    pop["rooms_pc"] = np.round(pop["rooms"] / pop["hhsize"], 4)
    pop["hhid"] = np.arange(1, N + 1)
    return pop


def draw_census(pop, rng):
    """1-in-10 systematic sample within each municipality, with expansion weights."""
    parts = []
    for hid, g in pop.groupby("HID", sort=True):
        k = 1 / CENSUS_SHARE
        start = rng.uniform(0, k)
        idx = np.floor(np.arange(start, len(g), k)).astype(int)
        take = g.iloc[idx]
        parts.append(take.assign(expwt=len(g) / len(take)))
    return pd.concat(parts, ignore_index=True)


def draw_survey(pop, rng):
    """Strata = county x urban/rural; PSUs (enumeration areas) with probability proportional to size;
    HH_PER_PSU households per PSU; design weight = inverse of the inclusion probability."""
    ea = pop.groupby("ea").agg(n=("hhid", "size"), county=("county", "first"), urban=("urban", "first"),
                               HID=("HID", "first")).reset_index()
    ea["stratum"] = ea.county * 10 + ea.urban
    size = ea.groupby("stratum")["n"].sum()
    alloc = np.maximum(6, np.round(N_PSU * size ** 0.7 / (size ** 0.7).sum())).astype(int)
    rows = []
    for st, g in ea.groupby("stratum"):
        g = g.sample(frac=1, random_state=int(rng.integers(1 << 31)))   # frame in random order
        a = min(int(alloc[st]), len(g))
        p = g["n"].to_numpy() / g["n"].sum()
        # systematic PPS
        cum = np.cumsum(p)
        pts = (rng.uniform(0, 1 / a) + np.arange(a) / a)
        pick = np.searchsorted(cum, pts)
        for j in np.unique(pick):
            e = g.iloc[j]
            pi1 = min(1.0, a * p[j])
            hh = pop[pop["ea"] == e.ea]
            m = min(HH_PER_PSU, len(hh))
            take = hh.sample(n=m, random_state=int(rng.integers(1 << 31)))
            rows.append(take.assign(psu=int(e.ea), strata=int(st), weight=1 / (pi1 * m / len(hh))))
    svy = pd.concat(rows, ignore_index=True)
    svy["computer"] = svy["_computer_svy"]
    return svy


README = """Albania example for wbsae-app: real boundaries, simulated households
===================================================================

Boundaries and municipal population totals are real; every household record is SIMULATED. The
welfare levels, poverty rates and maps you get from these files say nothing about poverty in
Albania. Use them to learn the app.

Files
-----
municipalities.shp (+ .shx .dbf .prj .cpg)  61 municipalities (2015 reform). Id column HID.
municipalities.zip                          the same shapefile in one zip.
counties.shp                                12 counties (qark). Id column county_id = 1CC (= HID // 100).
municipalities.csv                          lookup: HID, county, county_name, municipality, pop2011.
census.csv      {n_cen:,} households: a 1-in-10 sample of a simulated full population of
                {N:,} households ({P:,} people). expwt = expansion weight (about 10).
survey.csv      {n_svy:,} households in {n_psu} enumeration areas (psu), 8 per area, strata = county x
                urban/rural, with design weights (weight). Covers {n_mun_svy} of the 61 municipalities; the others
                are predicted from the census alone (hatched on the maps).
albania_settings.yml   settings that run on these files (Load settings in the app).

Codes
-----
county  1-12 in the ISO 3166-2:AL order (1 Berat, 2 Diber, 3 Durres, 4 Elbasan, 5 Fier,
        6 Gjirokaster, 7 Korce, 8 Kukes, 9 Lezhe, 10 Shkoder, 11 Tirane, 12 Vlore).
HID     municipality code 1CCMM: 1, county CC, number within county MM (e.g. 11104 = Tirane).
        Aggregation levels: 0 = municipality, 2 = county (1CC, e.g. 111 = Tirane county), 4 = national.
        The survey is representative by county (the settings mark county as the survey-representative
        level): the results open with the model against the survey's own county estimates.
        Codes have the same length everywhere, so that the levels mean the same thing.

Variables (household level; the same in both files unless noted)
---------
pcexp       consumption per person per month, lek (survey only). lnpcexp = log(pcexp).
hhsize      household size. children (0-14), elderly (65+), sh_child = children / hhsize.
head_age, head_female, head_educ (1 primary or less, 2 basic, 3 secondary, 4 university),
            with dummies educ_basic, educ_sec, educ_univ.
n_employed  employed members. rooms, rooms_pc = rooms per person.
water_in    piped water in the dwelling. toilet: flush toilet inside. car, washer, computer.
urban       1 = urban enumeration area. ea: enumeration area code (psu in the survey).

Built-in issue to find: `computer` is more common in the survey than in the census (the survey is
a year later and counts tablets). The comparison in step 2 flags it; leave it out of the model.
By county, a few other variables may also be flagged: with 14 variables x 12 counties, about 1 in 100
comparisons crosses the 1% threshold by chance. Look at the size of the difference before acting.

Poverty line: 4,891 lek per person per month; about 14% of the simulated population is below it.

Population note: the source gives Sarande the same 2011 population as Finiq (7,284), which looks like
an error; Sarande was set to the remainder of the 2011 national total (2,800,138), {sar:,} people.

Boundaries: Global Map Albania (version 2), municipalities, polbnda_alb. Geometry simplified for fast
maps, keeping shared borders.

To try
------
In the app: Load settings, give the full path of albania_settings.yml, Load file; then
Check data readiness (step 5) and Run (step 6). Or set the files up yourself: welfare lnpcexp
(tick "in logs" in step 2), area HID, household id hhid, survey weight weight, household size
hhsize, survey clusters psu, census expansion weight expwt, boundaries municipalities.shp with id HID at level 0.

Separate models by county (as the Lao poverty map): in step 1 choose county under Model groups; in step 2
write the groups, e.g. "north: 101, 102, 103, 104", "centre: 105, 106, 107, 108", "south: 109, 110, 111, 112".
A single county has only 3 to 7 municipalities, too few to estimate the area effects: the readiness check
says which ones and asks to pool them.
"""


def main(src, out):
    rng = np.random.default_rng(SEED)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    m = read_municipalities(src)
    geoms = simplify(list(m.geometry))
    write_shp(out / "municipalities", geoms,
              [(int(r.HID), int(r.county), r.county_name, r.municipality, int(r.pop2011)) for r in m.itertuples()],
              [("HID", "N", 6, 0), ("county", "N", 4, 0), ("cty_name", "C", 20, 0), ("muni_name", "C", 30, 0),
               ("pop2011", "N", 9, 0)])
    cty = m.assign(geometry=geoms).groupby(["county", "county_name"])["geometry"].apply(
        lambda gs: shapely.union_all(list(gs))).reset_index()
    write_shp(out / "counties", list(cty.geometry),
              [(100 + int(r.county), int(r.county), r.county_name) for r in cty.itertuples()],
              [("county_id", "N", 4, 0), ("county", "N", 4, 0), ("cty_name", "C", 20, 0)])
    import zipfile
    with zipfile.ZipFile(out / "municipalities.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for ext in (".shp", ".shx", ".dbf", ".prj", ".cpg"):
            z.write(out / f"municipalities{ext}", f"municipalities{ext}")
    m[["HID", "county", "county_name", "municipality", "pop2011"]].to_csv(out / "municipalities.csv", index=False)

    pop = make_population(m, rng)
    hh_vars = ["hhsize", "children", "elderly", "sh_child", "head_age", "head_female", "head_educ",
               "educ_basic", "educ_sec", "educ_univ",
               "n_employed", "rooms", "rooms_pc", "water_in", "toilet", "car", "washer", "computer", "urban"]
    cen = draw_census(pop, rng)
    cen["expwt"] = cen["expwt"].round(4)
    cen[["hhid", "county", "HID", "ea"] + hh_vars + ["expwt"]].to_csv(out / "census.csv", index=False)
    svy = draw_survey(pop, rng)
    svy["weight"] = svy["weight"].round(3)
    svy["lnpcexp"] = svy["lnpcexp"].round(6)
    svy[["hhid", "county", "HID", "psu", "strata"] + hh_vars + ["pcexp", "lnpcexp", "weight"]].to_csv(
        out / "survey.csv", index=False)

    from wbsae_app.config import RunConfig
    cfg = RunConfig(
        title="Albania example (real boundaries, simulated households)",
        survey_path="survey.csv", census_path="census.csv", census_rows="household", welfare="lnpcexp",
        area="HID", uniqid="hhid", survey_weight="weight", hhsize="hhsize", survey_hhsize="hhsize",
        census_weight="expwt", survey_cluster="psu",
        covariates=["hhsize", "sh_child", "head_female", "educ_basic", "educ_sec", "educ_univ", "n_employed", "rooms_pc", "water_in",
                    "toilet", "car", "washer", "urban", "water_in_m0"],
        area_means=["water_in"], area_means_level=0, method="h3", welfare_log=True,
        area_levels=[{"name": "municipality", "drop": 0}, {"name": "county", "drop": 2},
                     {"name": "national", "drop": 4}], rep_level=2,
        indicators=["fgt0", "fgt1"], plines=[PLINE], aggids=[0, 2, 4], mcrep=50, bsrep=50,
        profile_vars=["urban", "head_educ"], boundary_path="municipalities.shp", boundary_id="HID",
        boundary_level=0)
    cfg.save(out / "albania_settings.yml")
    w = pop["hhsize"]
    print(f"population {len(pop):,} households, {w.sum():,} people; headcount "
          f"{(w * (pop.pcexp < PLINE)).sum() / w.sum():.3f}; census {len(cen):,}; survey {len(svy):,} in "
          f"{svy.psu.nunique()} PSUs, {svy.HID.nunique()} municipalities")
    (out / "README.txt").write_text(README.format(
        n_cen=len(cen), N=len(pop), P=int(w.sum()), n_svy=len(svy), n_psu=svy.psu.nunique(),
        n_mun_svy=svy.HID.nunique(), sar=int(m.loc[m.muni_raw == "Sarande", "pop2011"].iloc[0])), encoding="utf-8")
    return out


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "example_data_albania")
