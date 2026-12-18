"""0.5.0: model diagnostics, stability check, saved draws and poverty profiles."""
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from wbsae_app import codegen, diagnostics, fitmodel, profiles, runner, stability
from wbsae_app.config import RunConfig
from wbsae_app.demo import make_demo
from wbsae_app.prep import prepare
from wbsae_app.readiness import ERROR, check


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    cfg = make_demo(tmp_path_factory.mktemp("cp"))
    cfg.mcrep, cfg.bsrep = 10, 3
    return cfg


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setenv("WBSAE_APP_RUNS", str(tmp_path / "runs"))


def svy_of(cfg):
    return prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))[0]


def wait(rd):
    for _ in range(600):
        st = runner.status(rd)
        if st.get("state") in ("done", "failed", "stopped"):
            return st
        time.sleep(0.25)
    raise TimeoutError


# ---- diagnostics ----
def test_diagnostics_arrays_and_plots(demo):
    r = fitmodel.fit(demo, svy_of(demo))
    g = r["diag"]
    assert len(g["y"]) == len(g["yhat"]) == len(g["eps"]) == 2800 and len(g["eta"]) == 280
    assert abs(np.corrcoef(g["y"], g["yhat"])[0, 1] ** 2 - r["r2"]) < 0.05
    assert diagnostics.hints(g, demo) == []                        # the demo model is well specified
    for svg in (diagnostics.area_effects_svg(g["eta"], g["eta_var"]), diagnostics.pred_actual_svg(g["yhat"], g["y"]),
                diagnostics.dist_svg(g["eps"], "x"), diagnostics.hetero_svg(g["yhat"], g["eps"])):
        assert svg.startswith("<svg") and "</svg>" in svg


def test_diagnostics_flag_bad_specification(demo):
    bad = RunConfig.from_dict({**demo.to_dict(), "welfare": "E_Y", "welfare_log": False, "transform": "none"})
    g = fitmodel.fit(bad, svy_of(bad))["diag"]
    tips = " ".join(diagnostics.hints(g, bad))
    assert "not close to normal" in tips and "Box-Cox" in tips and "alpha model" in tips


def test_moments():
    x = np.random.default_rng(0).normal(size=20000)
    m = diagnostics.moments(x)
    assert abs(m["skew"]) < 0.05 and abs(m["kurt"]) < 0.1
    assert diagnostics.moments(np.exp(x))["skew"] > 2


# ---- stability ----
@pytest.mark.parametrize("check_model", [fitmodel.fit, stability.check])
@pytest.mark.parametrize("problem", ["missing", "small_areas"])
def test_model_checks_explain_empty_survey_sample(demo, check_model, problem):
    svy = svy_of(demo)
    if problem == "missing":
        svy.loc[svy.index[::2], demo.covariates[0]] = np.nan
        svy.loc[svy.index[1::2], demo.covariates[1]] = np.nan
        message = "No complete survey rows"
    else:
        svy[demo.area] = np.arange(len(svy))
        message = "each survey area has fewer than 3"
    with pytest.raises(ValueError, match=message):
        check_model(demo, svy)


def test_stability_reports_areas_lost_after_complete_case_filter(demo):
    svy = svy_of(demo)
    svy.loc[svy.groupby(demo.area).cumcount() >= 2, demo.covariates[0]] = np.nan
    with pytest.raises(ValueError, match="each survey area has fewer than 3"):
        stability.check(demo, svy)


def test_stability_demo_is_stable(demo):
    r = stability.check(demo, svy_of(demo))
    assert r["k"] == 10 and len(r["folds"]) == 10 and r["areas"]["area"].nunique() == 280
    assert not r["coef"]["sign_change"].any() and r["warnings"] == []
    assert abs(r["summary"]["mean"]["bias"]) < 3 * r["summary"]["mean"]["se"]
    assert r["has_headcount"] and abs(r["summary"]["headcount"]["bias"]) < 0.03


def test_stability_flags_overfitting(demo):
    vs = ["elec", "educ", "rooms", "hhsize", "roof", "water"]
    cfg = RunConfig.from_dict({**demo.to_dict(), "area_means": vs, "covariates": demo.covariates + [f"{v}_m0" for v in vs]})
    r = stability.check(cfg, svy_of(cfg))
    assert any("change sign" in w for w in r["warnings"])


def test_stability_deterministic(demo):
    a = stability.check(demo, svy_of(demo))
    b = stability.check(demo, svy_of(demo))
    pd.testing.assert_frame_equal(a["coef"], b["coef"])


# ---- draws and profiles ----
def test_profiles_match_headline(demo, runs):
    cfg = RunConfig.from_dict({**demo.to_dict(), "profile_vars": ["urban", "roof"]})
    st = wait(runner.launch(cfg))
    assert st["state"] == "done", st
    rd = sorted(runner.runs_root().iterdir())[-1]
    assert (rd / "profiles.csv").exists() and (rd / "profiles_proc_stats.csv").exists()
    assert not (rd / "draws.wbsae").exists()                       # deleted: save_draws is off
    p = pd.read_csv(rd / "profiles.csv")
    est = pd.read_csv(rd / "estimates.csv")
    fg = next(c for c in est if c.startswith("avg_fgt0"))
    areas = est[est["Unit"] > 10000]
    head = (areas[fg] * areas["nIndividuals"]).sum() / areas["nIndividuals"].sum()
    for v in ("urban", "roof"):
        nat = p[(p["level"].astype(str) == "national") & (p["variable"] == v)]
        assert abs((nat["rate"] * nat["pop_share"]).sum() - head) < 1e-9
        assert abs(nat["pop_share"].sum() - 1) < 1e-9 and abs(nat["poor_share"].sum() - 1) < 1e-9
    a0 = p[(p["level"].astype(str) == "0") & (p["variable"] == "urban")]
    assert a0["Unit"].nunique() == 400
    # urban households are much less poor in the demo
    nat = p[(p["level"].astype(str) == "national") & (p["variable"] == "urban")].set_index("category")
    assert nat.loc[1.0, "rate"] < nat.loc[0.0, "rate"] / 2


def test_save_draws_and_scripts(demo, runs, tmp_path):
    cfg = RunConfig.from_dict({**demo.to_dict(), "save_draws": True, "profile_vars": ["urban"]})
    st = wait(runner.launch(cfg))
    assert st["state"] == "done"
    rd = sorted(runner.runs_root().iterdir())[-1]
    assert (rd / "draws.wbsae").exists()
    from wbsae._io import SaeFile
    assert len(profiles.draw_columns(SaeFile(str(rd / "draws.wbsae")))) == cfg.mcrep
    work = tmp_path / "w"
    work.mkdir()
    subprocess.run([sys.executable, str(rd / "scripts" / "run.py")], cwd=work, check=True, capture_output=True)
    pd.testing.assert_frame_equal(pd.read_csv(rd / "estimates.csv"), pd.read_csv(work / "estimates.csv"))
    pd.testing.assert_frame_equal(pd.read_csv(rd / "profiles_proc_stats.csv"),
                                  pd.read_csv(work / "profiles_proc_stats.csv"))
    assert 'sae_proc_stats("draws.wbsae"' in codegen.r_script(cfg)
    assert "sae proc stats, matasource" in codegen.stata_script(cfg) and "addvars(urban)" in codegen.stata_script(cfg)


def test_profile_checks(demo):
    bad = RunConfig.from_dict({**demo.to_dict(), "profile_vars": ["hhid"]})
    assert any("use a categorical" in i.message for i in check(bad) if i.level == ERROR)
    reml = RunConfig.from_dict({**demo.to_dict(), "method": "reml", "profile_vars": ["urban"]})
    assert any("not available" in i.message for i in check(reml))
    ok = RunConfig.from_dict({**demo.to_dict(), "profile_vars": ["urban"]})
    assert any("MB" in i.message for i in check(ok))


# ---- example data folder ----
def test_example_data(tmp_path, runs):
    from wbsae_app import geo
    from wbsae_app.example_data import write_example
    from wbsae_app.readiness import WARNING
    d = write_example(tmp_path / "ex")
    for f in ("survey.csv", "census.csv", "areas.shp", "areas.shx", "areas.dbf", "areas.prj", "areas.zip",
              "regions.shp", "example_settings.yml", "README.txt"):
        assert (d / f).exists(), f
    areas = geo.read_boundaries(d / "areas.shp")
    assert len(areas) == 400 and geo.id_columns(areas)[:1] == ["HID"]
    assert len(geo.read_boundaries(d / "areas.zip")) == 400
    regions = geo.read_boundaries(d / "regions.shp")
    assert len(regions) == 40
    cen = pd.read_csv(d / "census.csv")
    m = geo.match(regions, "region", 2, 2, sorted(set(cen["HID"] // 100)))
    assert m["matched"] == 40 and m["n_no_polygon"] == 0 and m["n_no_estimate"] == 0, m
    # each region's outline encloses its 10 areas: same total area
    def area(ring):
        return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:]))) / 2
    tot_a = sum(area(f.polygons[0][0]) for f in areas)
    tot_r = sum(area(f.polygons[0][0]) for f in regions)
    assert abs(tot_a - tot_r) < 1e-6 * tot_a
    cfg = RunConfig.load(d / "example_settings.yml")     # relative paths resolved from the yml folder
    assert Path(cfg.survey_path).is_absolute() and Path(cfg.boundary_path).name == "areas.shp"
    assert not [i for i in check(cfg) if i.level == ERROR]
    cfg.mcrep, cfg.bsrep = 10, 3
    st = wait(runner.launch(cfg))
    assert st["state"] == "done", st


def test_albania_example_folder():
    """The shipped Albania example (real boundaries, simulated households) is ready to run."""
    from wbsae_app import geo
    d = Path(__file__).resolve().parents[1] / "example_data_albania"
    if not d.exists():
        pytest.skip("example_data_albania not present")
    cfg = RunConfig.load(d / "albania_settings.yml")
    assert not [i for i in check(cfg) if i.level == ERROR]
    munis = geo.read_boundaries(d / "municipalities.shp")
    counties = geo.read_boundaries(d / "counties.shp")
    assert len(munis) == 61 and len(counties) == 12
    cen = pd.read_csv(cfg.census_path)
    assert geo.match(counties, "county_id", 2, 2, sorted(set(cen["HID"] // 100)))["matched"] == 12


def test_direct_intervals_use_psu(demo):
    """With PSUs, direct intervals exist at the area level; with areas as clusters they do not."""
    from wbsae_app import results
    svy = pd.read_csv(demo.survey_path)
    est = pd.DataFrame({"level": 0, "Unit": sorted(svy["HID"].unique())})
    est["avg_fgt0_14.12"], est["nIndividuals"], est["mse_avg_fgt0_14.12"] = 0.3, 100.0, 0.001
    d0 = results.direct_estimates(demo, est, "avg_fgt0_14.12", 0)
    assert d0["direct_se"].isna().all()
    # pairs of households as pseudo-PSUs inside each area
    svy["psu"] = svy["HID"] * 10 + svy.groupby("HID").cumcount() // 2
    p = Path(demo.survey_path).with_name("survey_psu.csv")
    svy.to_csv(p, index=False)
    cfg = RunConfig.from_dict({**demo.to_dict(), "survey_path": str(p), "survey_cluster": "psu"})
    d1 = results.direct_estimates(cfg, est, "avg_fgt0_14.12", 0)
    has_var = (d1["direct"] > 0) & (d1["direct"] < 1)      # some but not all sampled households poor
    assert d1.loc[has_var, "direct_se"].notna().all() and d1.loc[~has_var, "direct_se"].isna().all()
    assert d1["inside"].isna().equals(d1["direct_se"].isna())
    assert (d1["direct_lo"].dropna() >= 0).all() and (d1["direct_hi"].dropna() <= 1).all()
    assert any("PSUs" in i.message for i in check(cfg))


def test_benchmark_indicators_checked(tmp_path):
    from wbsae_app.demo import make_demo
    from wbsae_app.readiness import ERROR, check
    cfg = make_demo(tmp_path, n_obs=3000)
    cfg.benchmark_level, cfg.benchmark_indicators = 2, ["fgt0", "fgt1"]
    assert any("not fgt1" in i.message for i in check(cfg) if i.level == ERROR)
