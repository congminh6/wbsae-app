"""Maps: boundary files, code matching, levels, SVG output, readiness checks."""
import json
import time

import pytest
import shapefile

from wbsae_app import geo, results, runner
from wbsae_app.config import RunConfig
from wbsae_app.demo import make_demo
from wbsae_app.readiness import check


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    cfg = make_demo(tmp_path_factory.mktemp("mapdemo"), n_obs=20000)
    cfg.mcrep = cfg.bsrep = 5
    return cfg


def test_demo_boundaries_match_codes(demo):
    feats = geo.read_boundaries(demo.boundary_path)
    assert len(feats) == 400 and "HID" in geo.id_columns(feats)
    m = geo.match(feats, "HID", 0, 0, [10101, 14010, 99999])
    assert m["matched"] == 2 and m["no_polygon"] == [99999]
    m2 = geo.match(feats, "HID", 0, 2, list(range(101, 141)))       # parents: region codes
    assert m2["matched"] == 40 and m2["n_no_estimate"] == 0


def test_levels():
    assert geo.to_level(10203, 0, 2) == 102
    assert geo.to_level(102, 2, 2) == 102
    assert geo.to_level(102, 2, 0) is None                          # finer than the boundaries


def test_shapefile_and_zip(tmp_path, demo):
    feats = geo.read_boundaries(demo.boundary_path)[:5]
    base = tmp_path / "areas"
    with shapefile.Writer(str(base), shapeType=shapefile.POLYGON) as w:
        w.field("CODE", "N", 10)
        for f in feats:
            w.poly(f.polygons[0])
            w.record(f.props["HID"])
    got = geo.read_boundaries(str(base) + ".shp")
    assert [g.props["CODE"] for g in got] == [f.props["HID"] for f in feats]
    import zipfile
    z = tmp_path / "areas.zip"
    with zipfile.ZipFile(z, "w") as zz:
        for ext in ("shp", "shx", "dbf"):
            zz.write(f"{base}.{ext}", f"areas.{ext}")
    assert len(geo.read_boundaries(z)) == 5


def test_breaks_and_classes():
    b = geo.breaks(list(range(100)), "quantile")
    assert len(b) == 6 and geo.classify(0, b) == 0 and geo.classify(99, b) == 4
    assert geo.breaks([3, 3, 3]) == [3.0, 3.0]
    assert geo.breaks([float("nan")]) == []


def test_readiness_reports_maps(demo, tmp_path):
    msgs = [i.message for i in check(demo)]
    assert any("Maps: 400 of 400" in m for m in msgs)
    bad = RunConfig.from_dict({**demo.to_dict(), "boundary_id": "region"})       # region codes at level 0
    assert any("No boundary code matches" in i.message for i in check(bad))
    ok = RunConfig.from_dict({**demo.to_dict(), "boundary_id": "region", "boundary_level": 2})
    assert any("Maps: 40 of 40" in i.message for i in check(ok))
    missing = RunConfig.from_dict({**demo.to_dict(), "boundary_path": str(tmp_path / "nope.geojson")})
    assert any("cannot be read" in i.message for i in check(missing))


def test_map_from_run(demo, tmp_path, monkeypatch):
    monkeypatch.setenv("WBSAE_APP_RUNS", str(tmp_path / "runs"))
    rd = runner.launch(demo)
    for _ in range(400):
        if runner.status(rd).get("state") in ("done", "failed"):
            break
        time.sleep(0.25)
    assert runner.status(rd)["state"] == "done", runner.log_tail(rd)
    rep = (rd / "report.html").read_text(encoding="utf-8")
    assert "6. Results" in rep and "number of poor, by" in rep and rep.count("<path d=") >= 400
    est = results.load(rd)
    col = next(c for c in results.indicator_columns(est) if c.startswith("avg_fgt0"))
    svg, m = results.map_svg(est, demo, col, 0, label="Headcount")
    assert m["matched"] == 400 and svg.count("<path d=") >= 400
    assert 'url(#oos)' in svg                                        # 30% of demo areas are not sampled
    svg2, m2 = results.map_svg(est, demo, col, 2, measure="cv", method="equal")
    assert m2["matched"] == 40 and "Coefficient of variation" in svg2
    with pytest.raises(ValueError, match="no boundary"):
        results.map_svg(est, RunConfig.from_dict({**demo.to_dict(), "boundary_path": None}), col, 0)
