"""0.10: separate models by group and their recombination, model-aware scripts, crosswalk, area means at
several levels, the Lao checks (normality, xb, twentile), survey vs model at the representative level, the
report."""
import subprocess
import sys
import zipfile

import numpy as np
import pandas as pd
import pytest

from wbsae_app import checks, codegen, groups, results, worker
from wbsae_app.config import RunConfig
from wbsae_app.data import load_census, load_survey, read_table
from wbsae_app.demo import make_demo
from wbsae_app.prep import derived_names, prepare
from wbsae_app.readiness import ERROR, WARNING, check


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    d = tmp_path_factory.mktemp("gdemo")
    cfg = make_demo(d, n_obs=5000)
    cfg.mcrep, cfg.bsrep = 5, 3
    cfg.aggids = [0, 2, 4]
    return cfg


def regions(cfg):
    c = load_census(cfg)
    return sorted(set((c[cfg.area] // 100).astype(int)))


def grouped(base, **kw):
    regs = regions(base)
    d = base.to_dict()
    start = groups.model_settings(base)
    d.update(group_level=2, models=[
        {"name": "north", "units": regs[:20], **start},
        {"name": "south", "units": regs[20:], **start, "covariates": ["educ", "elec", "rooms"], "transform": "bcox"}])
    d.update(kw)
    d.pop("schema"), d.pop("app_version")
    return RunConfig.from_dict(d)


def run(cfg, rd):
    rd.mkdir(parents=True, exist_ok=True)
    cfg.save(rd / "config.yml")
    assert worker.run(rd) == 0, (rd / "run.log").read_text()
    return pd.read_csv(rd / "estimates.csv")


def test_sub_config_and_settings(base):
    cfg = grouped(base)
    assert groups.is_grouped(cfg) and not groups.is_grouped(base)
    s = groups.sub_config(cfg, 1)
    assert s.covariates == ["educ", "elec", "rooms"] and s.transform == "bcox" and s.models == []
    assert s.subset == {"level": 2, "units": regions(base)[20:]} and s.seed == base.seed + 2
    svy = load_survey(s)
    assert set((svy[cfg.area] // 100).astype(int)) <= set(regions(base)[20:])
    # settings file round trip keeps the models
    assert RunConfig.from_dict(cfg.to_dict()).models == cfg.models


def test_coverage_checks(base):
    regs = regions(base)
    cfg = grouped(base)
    assert not [i for i in check(cfg) if i.level == ERROR]
    gap = grouped(base, models=[{"name": "a", "units": regs[:10]}, {"name": "b", "units": regs[9:30]}])
    msgs = [i.message for i in check(gap)]
    assert any("is in two models" in m for m in msgs)
    assert any("in no model" in m for m in msgs)
    bad = grouped(base, models=[{"name": "a", "units": regs + [999]}])
    assert any("not in the census" in i.message for i in check(bad) if i.level == ERROR)


def test_grouped_run_recombination_and_script(base, tmp_path):
    cfg = grouped(base)
    rd = tmp_path / "run"
    est = run(cfg, rd)
    assert {"m01_north", "m02_south"} == {p.name for p in (rd / "models").iterdir()}
    subs = {n: pd.read_csv(rd / "models" / s / "estimates.csv") for n, s in (("north", "m01_north"),
                                                                            ("south", "m02_south"))}
    # units inside a group come from their own model, unchanged
    u = int(subs["south"]["Unit"].iloc[5])
    f0 = next(c for c in est.columns if c.startswith("avg_fgt0"))
    a = est[est["Unit"] == u].iloc[0]
    b = subs["south"][subs["south"]["Unit"] == u].iloc[0]
    assert a["model"] == "south" and a[f0] == pytest.approx(b[f0])
    # the nation: population-weighted, MSE = sum (N_g/N)^2 MSE_g
    nat = est[est["model"].str.startswith("combined")].iloc[0]
    g = pd.concat([s[s["Unit"] == nat["Unit"]] for s in subs.values()])
    w = g["nIndividuals"] / g["nIndividuals"].sum()
    for c in ("Mean", f0):
        assert nat[c] == pytest.approx(float((w * g[c]).sum()))
        assert nat[f"mse_{c}"] == pytest.approx(float((w ** 2 * g[f"mse_{c}"]).sum()))
    assert nat["nIndividuals"] == g["nIndividuals"].sum()
    # the Python script reproduces the recombined estimates exactly
    work = tmp_path / "w"
    work.mkdir()
    r = subprocess.run([sys.executable, str(rd / "scripts" / "run.py")], cwd=work, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    pd.testing.assert_frame_equal(est, pd.read_csv(work / "estimates.csv"))
    # R and Stata: one block per model, then the recombination
    rs, st = (rd / "scripts" / "run.R").read_text(), (rd / "scripts" / "run.do").read_text()
    for s in (rs, st):
        assert s.count("==== model ") == 2 and "recombination" in s
    assert "recombine_tables <- function(parts, group_level)" in rs and "floor(svy[[" in rs
    assert "keep if inlist(floor(" in st and "collapse (sum) nIndividuals" in st
    # workbook and report
    wb = pd.ExcelFile(rd / "results_full.xlsx")
    assert {"Models", "Fit and checks by model", "Coefficients by model"} <= set(wb.sheet_names)
    fits = pd.read_excel(wb, "Fit and checks by model")
    assert list(fits["model"]) == ["north", "south"] and fits["twentile_mean_abs_pp"].notna().all()
    assert (rd / "models" / "m02_south" / "results_full.xlsx").exists()
    html = (rd / "report.html").read_text(encoding="utf-8")
    assert "2 separate models by" in html and "Models: fit and checks" in html


def test_one_group_equals_national(base, tmp_path):
    regs = regions(base)
    one = grouped(base, models=[{"name": "all", "units": regs, **groups.model_settings(base)}])
    nat = RunConfig.from_dict({**{k: v for k, v in base.to_dict().items() if k not in ("schema", "app_version")},
                               "seed": base.seed + 1})
    e1, e2 = run(one, tmp_path / "one"), run(nat, tmp_path / "nat")
    e1 = e1.drop(columns="model")
    e1.loc[e1["Unit"] == 1, "Unit"] = 0          # the nation: its code 1 here, sae's 0 in a national run
    e1 = e1.sort_values("Unit").reset_index(drop=True)
    e2 = e2.sort_values("Unit").reset_index(drop=True)
    e1["Unit"] = e1["Unit"].astype(float)
    pd.testing.assert_frame_equal(e1, e2, check_dtype=False)


def test_crosswalk_and_area_means_levels(base, tmp_path):
    svy = read_table(base.survey_path).copy()
    svy["oldcode"] = svy[base.area] + 900000                   # the survey uses other codes
    svy.drop(columns=base.area).rename(columns={"oldcode": base.area}).to_csv(tmp_path / "svy.csv", index=False)
    cw = pd.DataFrame({"old": sorted(svy["oldcode"].unique())})
    cw["new"] = cw["old"] - 900000
    cw.to_csv(tmp_path / "cw.csv", index=False)
    d = {k: v for k, v in base.to_dict().items() if k not in ("schema", "app_version")}
    d.update(survey_path=str(tmp_path / "svy.csv"), crosswalk_path=str(tmp_path / "cw.csv"), crosswalk_from="old",
             crosswalk_to="new", area_means=["elec"], area_means_level=0, area_means_levels=[2])
    cfg = RunConfig.from_dict(d)
    assert (load_survey(cfg)[cfg.area].to_numpy() == read_table(base.survey_path)[base.area].to_numpy()).all()
    assert derived_names(cfg) == ["elec_m0", "elec_m2"]
    s, c = prepare(cfg, read_table(cfg.survey_path), read_table(cfg.census_path))
    assert {"elec_m0", "elec_m2"} <= set(s) and s["elec_m2"].nunique() <= 40
    cfg.covariates = cfg.covariates + ["elec_m0", "elec_m2"]
    assert not [i for i in check(cfg) if i.level == ERROR]
    rd = tmp_path / "run"
    est = run(cfg, rd)
    py = (rd / "scripts" / "run.py").read_text()
    assert "crosswalk" in py and "// 10**2" in py
    assert "_cw_to" in (rd / "scripts" / "run.do").read_text() and "match(" in (rd / "scripts" / "run.R").read_text()
    work = tmp_path / "w"
    work.mkdir()
    r = subprocess.run([sys.executable, str(rd / "scripts" / "run.py")], cwd=work, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    pd.testing.assert_frame_equal(est, pd.read_csv(work / "estimates.csv"))
    bad = RunConfig.from_dict({**d, "crosswalk_to": "nope"})
    assert any("crosswalk" in i.message for i in check(bad) if i.level == ERROR)


def test_lao_checks(base):
    svy, cen = prepare(base, read_table(base.survey_path), read_table(base.census_path))
    r = checks.run_all(base, svy, cen, reps=20)
    nm = r["normality"].set_index("variable")
    assert nm.loc["Household residuals", "n"] > 1000 and 0 <= nm.loc["Household residuals", "shapiro_p"] <= 1
    assert abs(nm.loc["Household residuals", "skew"]) < 0.5           # the demo is simulated with normal errors
    assert r["xb"]["summary"]["mid_max_abs_gap_sd"] < 0.3
    tw = r["twentile"]
    assert list(tw["percentile"]) == list(range(5, 100, 5))
    assert tw["in_sample_diff_pp"].abs().mean() < 2 and tw["out_of_sample_diff_pp"].abs().mean() < 4
    assert {"check_qq_residuals.svg", "check_twentile_pp.svg", "check_xb_by_quantile.svg"} <= set(r["figs"])
    assert checks.normality(np.random.default_rng(1).exponential(size=500))["reading"].startswith("skewed")


def test_report_rep_comparison_and_number_poor(base, tmp_path):
    rd = tmp_path / "run"
    est = run(base, rd)
    e = results.load(rd)
    rc = results.rep_comparison(base, e)
    assert set(rc["level"]) == {2, 4} and rc["inside"].notna().any()
    assert results.rep_summary(rc)
    wb = pd.ExcelFile(rd / "results_full.xlsx")
    assert {"Survey vs model", "Normality", "xb check", "Twentile check"} <= set(wb.sheet_names)
    l0 = pd.read_excel(wb, "Estimates L0")
    c = next(c for c in est.columns if c.startswith("avg_fgt0"))
    assert np.allclose(l0[f"{c}_number_poor"], l0[c] * l0["nIndividuals"])
    cov = pd.read_excel(wb, "Covariates (all)")
    assert "pct_diff" in cov
    html = (rd / "report.html").read_text(encoding="utf-8")
    for h in ("1. Summary", "2. Introduction", "3. Data", "4. Comparability", "5. Method", "6. Validation",
              "7. Results", "8. Conclusions", "9. Limitations", "10. Appendices", "11. References"):
        assert h in html
    with zipfile.ZipFile(rd / "report.docx") as z:
        doc = z.read("word/document.xml").decode()
    assert "6. Validation" in doc and "<w:tbl>" in doc
    assert est is not None


def test_single_unit_models_keep_their_rows(base, tmp_path):
    """A model with one unit at the group level: sae numbers its region and nation rows 0. Every region
    must still appear once, and the nation must add up each population once (bug found on Albania)."""
    regs = regions(base)
    start = groups.model_settings(base)
    cfg = grouped(base, models=[{"name": f"r{u}", "units": [u], **start} for u in regs[:3]]
                  + [{"name": "rest", "units": regs[3:], **start}])
    rd = tmp_path / "run"
    est = run(cfg, rd)
    lv = est["Unit"].astype("int64").astype(str).str.len()
    assert (lv == lv.max() - 2).sum() == len(regs)                        # every region once
    nat = est[lv == lv.min()]
    assert len(nat) == 1 and nat["model"].iloc[0].count(",") == 3          # four models, each once
    regions_rows = est[lv == lv.max() - 2]
    assert nat["nIndividuals"].iloc[0] == pytest.approx(regions_rows["nIndividuals"].sum())
    assert set(regions_rows.loc[regions_rows["model"] == "r" + str(regs[0]), "Unit"].astype(int)) == {regs[0]}
    work = tmp_path / "w"
    work.mkdir()
    r = subprocess.run([sys.executable, str(rd / "scripts" / "run.py")], cwd=work, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    pd.testing.assert_frame_equal(est, pd.read_csv(work / "estimates.csv"))
