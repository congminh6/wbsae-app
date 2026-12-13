"""Write an example data set to a folder: survey, census, boundary shapefiles and a settings file.

    uv run python -m wbsae_app.example_data example_data

The data are the app's demo (see demo.py): 400 areas with codes 1RRAA (40 regions x 10 areas), a
census of about 20,000 households, a survey of 2,800 households in 280 of the areas.
"""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

from .demo import make_demo

WGS84 = ('GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],'
         'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]')

README = """Example data for wbsae-app (simulated)
=====================================

survey.csv      2,800 households in 280 areas (10 per area), with survey weights.
                Y = log welfare per person (tick "in logs" in step 2), E_Y = welfare in levels.
census.csv      about 20,000 households in all 400 areas. No welfare.
areas.shp       boundaries of the 400 areas (with .shx, .dbf, .prj). Id column HID (= area code).
areas.zip       the same shapefile in one zip, which the app also reads.
regions.shp     boundaries of the 40 regions. Id column region (= the area code without its last
                two digits, i.e. aggregation level 2).
areas.geojson   the area boundaries as GeoJSON.
example_settings.yml   settings that run on these files (Load settings in the app).

Area codes: 1RRAA, region RR (01-40), area AA (01-10). Aggregation levels: 0 = area, 2 = region,
4 = national. The survey is representative by region (the survey-representative level in the settings).
Covariates: educ (years), elec (0/1), rooms, hhsize, urban (0/1), roof (1-4, categorical),
water (0/1). `water` is defined differently in the survey and the census on purpose: the
survey-census comparison in step 2 flags it.

To try:
1. In the app: Load settings, give the full path of example_settings.yml, Load file.
2. Step 5: Check data readiness, then Run (step 6).
Or set the files yourself in steps 1-2: welfare Y, area HID, id hhid, weight weights,
household size hhsize, covariates educ elec rooms hhsize urban; boundary areas.shp with id HID
at level 0 (or regions.shp with id region at level 2).
"""


def _clockwise(ring):
    a = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:]))
    return ring if a < 0 else ring[::-1]        # shapefile outer rings run clockwise


def _write_shp(stem: Path, id_field: str, rows):
    import shapefile  # pyshp
    with shapefile.Writer(str(stem), shapeType=shapefile.POLYGON) as w:
        w.field(id_field, "N", 8, 0)
        if rows and "region" in rows[0][0] and id_field != "region":
            w.field("region", "N", 6, 0)
        for props, ring in rows:
            w.poly([_clockwise([tuple(p) for p in ring])])
            w.record(*([props[id_field]] + ([props["region"]] if len(w.fields) > 2 else [])))
    stem.with_suffix(".prj").write_text(WGS84, encoding="ascii")


def _region_rings(feats):
    """Outer boundary of each region: the union of its areas' rings (they share edges exactly)."""
    edges = {}
    for f in feats:
        ring = [tuple(p) for p in f["geometry"]["coordinates"][0]]
        r = f["properties"]["region"]
        for a, b in zip(ring, ring[1:]):
            key = frozenset((a, b))
            d = edges.setdefault(r, {})
            if key in d:
                del d[key]                        # shared by two areas: inside the region
            else:
                d[key] = (a, b)
    out = []
    for r, d in sorted(edges.items()):
        nxt = {a: b for a, b in d.values()}
        start = min(nxt)
        ring, p = [start], nxt[start]
        while p != start:
            ring.append(p)
            p = nxt[p]
        ring.append(start)
        out.append(({"region": r}, ring))
    return out


def write_example(folder) -> Path:
    folder = Path(folder)
    cfg = make_demo(folder)
    feats = json.loads((folder / "areas.geojson").read_text(encoding="utf-8"))["features"]
    _write_shp(folder / "areas", "HID", [(f["properties"], f["geometry"]["coordinates"][0]) for f in feats])
    _write_shp(folder / "regions", "region", _region_rings(feats))
    with zipfile.ZipFile(folder / "areas.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for ext in (".shp", ".shx", ".dbf", ".prj"):
            z.write(folder / f"areas{ext}", f"areas{ext}")
    cfg.title = "Example data (simulated)"
    cfg.survey_path, cfg.census_path, cfg.boundary_path = "survey.csv", "census.csv", "areas.shp"
    cfg.profile_vars = ["urban", "roof"]
    cfg.mcrep, cfg.bsrep = 50, 50
    cfg.save(folder / "example_settings.yml")
    (folder / "README.txt").write_text(README, encoding="utf-8")
    return folder


if __name__ == "__main__":
    print(write_example(sys.argv[1] if len(sys.argv) > 1 else "example_data"))
