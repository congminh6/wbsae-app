"""0.4.0 features: census expansion factor, missing-value report, area means, covariate comparison,
model check and selection, benchmarking, direct vs model estimates."""
import subprocess
import sys
import time

import numpy as np
import pandas as pd
import pytest

from wbsae_app import codegen, compare, fitmodel, results, runner
from wbsae_app.config import RunConfig
from wbsae_app.demo import make_demo
from wbsae_app.methods import PW, WBM, census_pw
from wbsae_app.prep import completeness, prepare
from wbsae_app.readiness import ERROR, WARNING, check


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    cfg = make_demo(tmp_path_factory.mktemp("feat"))
    cfg.mcrep = cfg.bsrep = 5
    return cfg


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setenv("WBSAE_APP_RUNS", str(tmp_path / "runs"))


def frames(cfg):
    return pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path)


def wait(rd):
    for _ in range(600):
        st = runner.status(rd)
        if st.get("state") in ("done", "failed", "stopped"):
            return st
        time.sleep(0.25)
    raise TimeoutError


def sample_census(demo, tmp_path, frac=0.5):
    cen = pd.read_csv(demo.census_path).sample(frac=frac, random_state=3).assign(expf=1 / frac)
    p = tmp_path / "census_sample.csv"
    cen.to_csv(p, index=False)
    return RunConfig.from_dict({**demo.to_dict(), "census_path": str(p), "census_weight": "expf"})


# ---- census expansion factor ----
def test_expansion_factor_weight(demo, tmp_path):
    cfg = sample_census(demo, tmp_path)
    assert census_pw(cfg) == PW
    svy, cen = prepare(cfg, *frames(cfg))
    assert np.allclose(cen[PW], cen["hhsize"] * 2)
    person = RunConfig.from_dict({**cfg.to_dict(), "census_rows": "person"})
    _, cen2 = prepare(person, *frames(person))
    assert np.allclose(cen2[PW], 2.0)
    assert census_pw(demo) == "hhsize"                       # no factor: household size as before


def test_expansion_factor_restores_population(demo, tmp_path, runs):
    full = wait(runner.launch(demo))
    assert full["state"] == "done"
    rd_full = sorted(runner.runs_root().iterdir())[-1]
    cfg = sample_census(demo, tmp_path)
    st = wait(runner.launch(cfg))
    assert st["state"] == "done"
    rd = sorted(runner.runs_root().iterdir())[-1]
    pop_full = pd.read_csv(rd_full / "estimates.csv")["nIndividuals"].sum()
    pop_sample = pd.read_csv(rd / "estimates.csv")["nIndividuals"].sum()
    assert abs(pop_sample / pop_full - 1) < 0.02


def test_expansion_factor_checks(demo, tmp_path):
    cfg = sample_census(demo, tmp_path)
    assert any("stands for" in i.message for i in check(cfg))
    bad = RunConfig.from_dict({**cfg.to_dict(), "census_weight": "nope"})
    assert any("not in the census" in i.message for i in check(bad) if i.level == ERROR)


# ---- missing values ----
def test_completeness_report(demo, tmp_path):
    svy = pd.read_csv(demo.survey_path)
    svy.loc[:24, "educ"] = np.nan                            # first 2.5 areas (10 households each)
    p = tmp_path / "svy_missing.csv"
    svy.to_csv(p, index=False)
    cfg = RunConfig.from_dict({**demo.to_dict(), "survey_path": str(p)})
    comp = completeness(cfg, *prepare(cfg, svy, pd.read_csv(cfg.census_path)))
    assert comp["survey"]["kept"] == len(svy) - 25 and len(comp["survey_areas_lost"]) == 2
    msgs = [i.message for i in check(cfg)]
    assert any("25 of 2,800 rows" in m for m in msgs) and any("become out of sample" in m for m in msgs)


# ---- area means ----
def test_area_means_values_and_scripts(demo, tmp_path, runs):
    cfg = RunConfig.from_dict({**demo.to_dict(), "area_means": ["elec", "educ"], "area_means_level": 2,
                               "covariates": demo.covariates + ["elec_m2"]})
    svy, cen = prepare(cfg, *frames(cfg))
    expect = cen.groupby(cen["HID"] // 100)["elec"].mean()
    assert np.allclose(svy["elec_m2"], (svy["HID"] // 100).map(expect))
    assert "educ_m2" in cen and cen["elec_m2"].notna().all()
    st = wait(runner.launch(cfg))
    assert st["state"] == "done"
    rd = sorted(runner.runs_root().iterdir())[-1]
    work = tmp_path / "w"
    work.mkdir()
    subprocess.run([sys.executable, str(rd / "scripts" / "run.py")], cwd=work, check=True, capture_output=True)
    pd.testing.assert_frame_equal(pd.read_csv(rd / "estimates.csv"), pd.read_csv(work / "estimates.csv"))
    r, s = codegen.r_script(cfg), codegen.stata_script(cfg)
    assert 'cen[["elec_m2"]] <- as.numeric(m[as.character(uc)])' in r
    assert "bysort _u: egen double elec_m2 = mean(elec)" in s and "merge m:1 _u" in s


def test_weighted_area_means(demo, tmp_path):
    cfg = sample_census(demo, tmp_path)
    cfg = RunConfig.from_dict({**cfg.to_dict(), "area_means": ["elec"]})
    cen = pd.read_csv(cfg.census_path)
    cen.loc[cen.index[::2], "expf"] = 4.0                    # unequal factors: weighted mean differs
    p = tmp_path / "cen_w.csv"
    cen.to_csv(p, index=False)
    cfg = RunConfig.from_dict({**cfg.to_dict(), "census_path": str(p)})
    _, c2 = prepare(cfg, pd.read_csv(cfg.survey_path), cen)
    g = cen.groupby("HID")
    exp = (g.apply(lambda d: np.average(d["elec"], weights=d["expf"])))
    assert np.allclose(c2.groupby("HID")["elec_m0"].first(), exp)


def test_prepare_group_keeps_original_frames_unchanged(demo):
    svy, cen = frames(demo)
    original_svy, original_cen = svy.copy(), cen.copy()
    unit = int(cen["HID"].iloc[0] // 100)
    cfg = RunConfig.from_dict({**demo.to_dict(), "subset": {"level": 2, "units": [unit]},
                               "area_means": ["elec"]})
    prepared_svy, prepared_cen = prepare(cfg, svy, cen)
    pd.testing.assert_frame_equal(svy, original_svy)
    pd.testing.assert_frame_equal(cen, original_cen)
    assert (prepared_cen["HID"] // 100 == unit).all()
    assert len(prepared_cen) < len(cen)
    assert "elec_m0" in prepared_svy and "elec_m0" in prepared_cen


# ---- comparison ----
def test_comparison_flags_mismatched_variable(demo):
    svy, cen = frames(demo)
    t = compare.compare(demo, svy, cen, ["educ", "elec", "rooms", "hhsize", "urban", "roof", "water"]).set_index("variable")
    assert t.loc["water", "flags"] == ["shares"]
    assert all(not t.loc[v, "flags"] for v in ["educ", "elec", "rooms", "hhsize", "urban", "roof"])
    assert t.loc["educ", "kind"] == "continuous" and t.loc["elec", "kind"] == "binary"
    cfg = RunConfig.from_dict({**demo.to_dict(), "covariates": demo.covariates + ["water"]})
    assert any("'water'" in i.message for i in check(cfg) if i.level == WARNING)


def test_domain_comparison_matches_individual_domain_calculations():
    cfg = RunConfig(area="area", survey_weight="w", census_weight="w")
    svy = pd.DataFrame({"area": [11, 12, 21, 22, np.nan, np.inf], "x": [1, 2, 1, 3, 5, 6],
                        "w": [1, 2, 1, 2, 1, 1]})
    cen = pd.DataFrame({"area": [22, 21, 11, 12, np.inf], "x": [3, 1, 2, 1, 6],
                        "w": [2, 1, 1, 3, 1]})
    actual = compare.compare(cfg, svy, cen, ["x"], domain_level=1)
    xs, xc = svy["x"].to_numpy(float), cen["x"].to_numpy(float)
    ws, wc = svy["w"].to_numpy(float), cen["w"].to_numpy(float)
    ds, dc = np.floor(svy["area"].to_numpy() / 10), np.floor(cen["area"].to_numpy() / 10)
    kind = compare.kind(pd.Series(np.concatenate([xs, xc])))
    expected = []
    for domain in (1, 2):
        si, ci = ds == domain, dc == domain
        expected.append({"variable": "x", "domain": domain, "n_survey": int(si.sum()),
                         **compare.compare_one(xs[si], ws[si], xc[ci], wc[ci],
                                               svy["area"].to_numpy()[si], kind, national=False)})
    pd.testing.assert_frame_equal(actual, pd.DataFrame(expected))


def test_best_subsets_maximizes_adjusted_r2_per_size(monkeypatch):
    import wbsae

    rng = np.random.default_rng(42)
    n = 80
    svy = pd.DataFrame({"area": np.repeat(np.arange(8), 10),
                        "strong": rng.normal(size=n), "weak": rng.normal(size=n),
                        "noise": rng.normal(size=n)})
    svy["welfare"] = 3 * svy["strong"] + 0.4 * svy["weak"] + rng.normal(size=n)
    cfg = RunConfig(area="area", welfare="welfare", covariates=["strong", "weak", "noise"],
                    selection_metric="adj_r2")
    monkeypatch.setattr(wbsae, "stepvif", lambda data, candidates, weights, threshold: candidates)
    result = fitmodel.select(cfg, svy, "vselect_best")
    assert result.scores[0]["variables"] == ["strong"]
    assert result.xvarlist == ["strong", "weak"]


def test_comparison_by_domain_and_range(demo):
    svy, cen = frames(demo)
    dom = compare.compare(demo, svy, cen, ["educ", "water"], domain_level=2)
    s = compare.domain_summary(dom).set_index("variable")
    assert s.loc["water", "domains_flagged"] > s.loc["educ", "domains_flagged"]
    cen2 = cen.copy()
    cen2.loc[cen2.index[:500], "educ"] = 40                  # census values far outside the survey range
    t = compare.compare(demo, svy, cen2, ["educ"]).iloc[0]
    assert "outside survey range" in t["flags"]
    assert "<svg" in compare.cdf_svg(demo, svy, cen, "educ") and "<rect" in compare.cdf_svg(demo, svy, cen, "roof")


def test_weighted_ks_matches_unweighted_case():
    rng = np.random.default_rng(0)
    a, b = rng.normal(size=300), rng.normal(0.3, 1, 400)
    ks = compare.wks(a, np.ones(300), b, np.ones(400))
    grid = np.sort(np.r_[a, b])
    ref = np.max(np.abs(np.searchsorted(np.sort(a), grid, "right") / 300 - np.searchsorted(np.sort(b), grid, "right") / 400))
    assert abs(ks - ref) < 1e-12


# ---- model check ----
def test_fit_model_diagnostics(demo):
    svy, _ = prepare(demo, *frames(demo))
    r = fitmodel.fit(demo, svy)
    assert 0.35 < r["r2"] < 0.6 and 0 < r["area_share"] < 0.3 and r["n"] == 2800
    assert set(r["coef"]["variable"]) == set(demo.covariates) | {"_cons"}
    weak = RunConfig.from_dict({**demo.to_dict(), "covariates": ["roof", "water"]})
    rw = fitmodel.fit(weak, prepare(weak, *frames(weak))[0])
    assert any("R² is" in w for w in rw["warnings"])


def test_select_covariates(demo):
    cfg = RunConfig.from_dict({**demo.to_dict(), "covariates": demo.covariates + ["water", "roof"]})
    svy, _ = prepare(cfg, *frames(cfg))
    for method in ("sae_auto", "stepwise_backward", "stepwise_forward", "aic_backward", "aic_forward",
                   "vselect_best", "vselect_forward", "vselect_backward"):
        a = fitmodel.select(cfg, svy, method)
        assert {"educ", "elec", "hhsize"} <= set(a.xvarlist) and set(a.xvarlist) <= set(cfg.covariates), method
    assert fitmodel.select(cfg, svy).method == "sae auto model"


# ---- benchmarking and direct estimates ----
def test_benchmarking_run(demo, runs, tmp_path):
    cfg = RunConfig.from_dict({**demo.to_dict(), "benchmark_level": 2, "benchmark_indicators": ["fgt0", "mean"]})
    svy, _ = prepare(cfg, *frames(cfg))
    assert np.allclose(svy[WBM], svy["weights"] * svy["hhsize"])
    st = wait(runner.launch(cfg))
    assert st["state"] == "done", st
    rd = sorted(runner.runs_root().iterdir())[-1]
    est = results.load(rd)
    assert any(c.startswith("bm_fgt0") for c in est) and "bm_Mean" in est
    assert "Poverty headcount, line" in " ".join(results.indicator_columns(est).values())
    bad = RunConfig.from_dict({**cfg.to_dict(), "survey_weight": None})
    assert any("needs the survey sampling weight" in i.message for i in check(bad))
    s = codegen.stata_script(cfg)
    assert "benchmarklevel(2)" in s and "bmindicator(FGT0 MEAN)" in s and f"gen double {WBM}" in s


def test_direct_estimates_match_wbsae(demo, runs):
    import wbsae
    st = wait(runner.launch(demo))
    assert st["state"] == "done"
    rd = sorted(runner.runs_root().iterdir())[-1]
    est = results.load(rd)
    col = next(c for c in est if c.startswith("avg_fgt0"))
    d = results.direct_estimates(demo, est, col, 2)
    svy = pd.read_csv(demo.survey_path)
    ref = wbsae.direct_indicators(np.exp(svy["Y"]), svy["weights"] * svy["hhsize"], svy["HID"], [2], ["fgt0"],
                                  demo.plines)
    m = d.merge(ref, on="Unit")
    assert np.allclose(m["direct"], m[next(c for c in ref if c.startswith("avg_fgt0"))])
    s = results.direct_summary(d)
    assert s["units"] == 40 and s["inside"] >= 30
    assert "<circle" in results.direct_svg(d, True, "x")
    with pytest.raises(ValueError):
        results.direct_estimates(demo, est, "avg_gini", 2)
